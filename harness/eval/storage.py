"""Recoverable per-model evaluation leases and immutable receipts."""
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import sqlite3
from statistics import median
import time
import uuid

from harness.tasks import STATE
from .contracts import canonical, fingerprint


class StudioCapacityError(ValueError):
    """A private Studio admission quota would be exceeded."""


class Ledger:
    def __init__(self, path=None, dsn=None):
        self.path = path or STATE / "evaluation.sqlite3"
        self.dsn = dsn if dsn is not None else os.getenv("EVAL_DATABASE_URL")
        if dsn is None and not self.dsn and os.getenv("EVAL_DATABASE_PASSWORD_FILE"):
            from urllib.parse import quote
            secret = Path(os.environ["EVAL_DATABASE_PASSWORD_FILE"]).read_text().strip()
            self.dsn = "postgresql://relay:" + quote(secret, safe="") + "@eval-postgres:5432/evaluation"
        if not self.dsn:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.db(write=True) as db:
            self.execute(db, """CREATE TABLE IF NOT EXISTS editions (
                seal TEXT PRIMARY KEY, record TEXT NOT NULL, created DOUBLE PRECISION NOT NULL
            )""")
            self.execute(db, """CREATE TABLE IF NOT EXISTS jobs (
                seal TEXT NOT NULL, ordinal INTEGER NOT NULL, model TEXT NOT NULL,
                state TEXT NOT NULL, lease TEXT, expires DOUBLE PRECISION, result TEXT,
                PRIMARY KEY(seal, ordinal, model), FOREIGN KEY(seal) REFERENCES editions(seal)
            )""")
            self.execute(db, "CREATE INDEX IF NOT EXISTS eval_claim ON jobs(seal,state,ordinal)")
            self.execute(db, """CREATE TABLE IF NOT EXISTS studio_editions (
                seal TEXT PRIMARY KEY, owner TEXT NOT NULL, FOREIGN KEY(seal) REFERENCES editions(seal)
            )""")
            self.execute(db, "CREATE INDEX IF NOT EXISTS studio_owner ON studio_editions(owner)")
            self.execute(db, "CREATE TABLE IF NOT EXISTS studio_admission (id INTEGER PRIMARY KEY)")
            self.execute(db, "INSERT INTO studio_admission VALUES(1) ON CONFLICT(id) DO NOTHING")

    @contextmanager
    def db(self, *, write=False):
        if self.dsn:
            import psycopg
            from psycopg.rows import dict_row
            with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
                yield connection
        else:
            connection = sqlite3.connect(self.path, timeout=15)
            connection.row_factory = sqlite3.Row
            try:
                with connection:
                    if write:
                        connection.execute("BEGIN IMMEDIATE")
                    yield connection
            finally:
                connection.close()

    def execute(self, db, query, args=()):
        return db.execute(query.replace("?", "%s") if self.dsn else query, args)

    def seal(self, edition, models, *, owner=None, limits=None):
        record = {"edition": edition.model_dump(mode="json"),
                  "models": {model.id: model.public() for model in models}}
        seal = fingerprint({"owner": owner, "record": record}) if owner else fingerprint(record)
        with self.db(write=True) as db:
            if owner:
                if edition.visibility != "private" or limits is None:
                    raise ValueError("Studio ownership requires a private edition and quotas")
                self.studio_capacity(db, owner, seal, len(edition.cases) * len(models), limits)
            inserted = self.execute(db, """INSERT INTO editions(seal,record,created) VALUES(?,?,?)
                ON CONFLICT(seal) DO NOTHING""", (seal, canonical(record), time.time()))
            if inserted.rowcount:
                if owner:
                    self.execute(db, "INSERT INTO studio_editions(seal,owner) VALUES(?,?)", (seal, owner))
                for ordinal in range(len(edition.cases)):
                    for key in edition.models:
                        self.execute(db, "INSERT INTO jobs(seal,ordinal,model,state) VALUES(?,?,?,'queued')",
                                     (seal, ordinal, key))
        return seal

    def studio_capacity(self, db, owner, seal, submitted, limits):
        lock = " FOR UPDATE" if self.dsn else ""
        self.execute(db, "SELECT id FROM studio_admission WHERE id=1" + lock).fetchone()
        if self.execute(db, "SELECT 1 FROM studio_editions WHERE seal=? AND owner=?", (seal, owner)).fetchone():
            return
        rows = self.execute(db, """SELECT owner,count(*) AS count FROM jobs JOIN studio_editions
            USING(seal) WHERE state IN ('queued','running') GROUP BY owner""").fetchall()
        counts = {row["owner"]:row["count"] for row in rows}
        if counts.get(owner, 0) + submitted > limits.owner_jobs or sum(counts.values()) + submitted > limits.total_jobs:
            raise StudioCapacityError("Studio queue capacity reached. Retry when earlier jobs finish.")

    def owned(self, seal, owner):
        with self.db() as db:
            return bool(self.execute(db, "SELECT 1 FROM studio_editions WHERE seal=? AND owner=?",
                                     (seal, owner)).fetchone())

    def pending(self):
        with self.db() as db:
            rows=self.execute(db,"""SELECT DISTINCT seal FROM jobs
                WHERE state='queued' OR (state='running' AND expires<=?)
                ORDER BY seal LIMIT 24""",(time.time(),)).fetchall()
        return [row["seal"] for row in rows]

    def get(self, seal):
        with self.db() as db:
            row = self.execute(db, "SELECT record FROM editions WHERE seal=?", (seal,)).fetchone()
        return json.loads(row["record"]) if row else None

    def list(self, *, participant=None):
        with self.db() as db:
            sql = "SELECT editions.seal, record FROM editions"
            args = ()
            if participant is not None:
                visibility = "record::jsonb#>>'{edition,visibility}'" if self.dsn else "json_extract(record,'$.edition.visibility')"
                sql += f" LEFT JOIN studio_editions USING(seal) WHERE owner=? OR {visibility}='public'"
                args = (participant,)
            rows = self.execute(db, sql + " ORDER BY created DESC LIMIT 50", args).fetchall()
        return [{"seal": row["seal"], **self.summary(json.loads(row["record"]))} for row in rows]

    def scores(self, seal):
        fields = ("(result::jsonb->>'verified')::boolean AS verified, (result::jsonb->>'duration_ms')::float AS ms, "
                  "(result::jsonb#>>'{checks,canonical_exact}')::boolean AS exact, (result::jsonb->>'iterations')::int AS iterations"
                  if self.dsn else "json_extract(result,'$.verified') AS verified, json_extract(result,'$.duration_ms') AS ms, "
                  "json_extract(result,'$.checks.canonical_exact') AS exact, json_extract(result,'$.iterations') AS iterations")
        with self.db() as db:
            rows = self.execute(db, f"SELECT model,{fields} FROM jobs WHERE seal=? AND state='complete'", (seal,)).fetchall()
        scores = {}
        for row in rows:
            values = scores.setdefault(row["model"], {"verified":0,"total":0,"times":[],"steps":[],"exact":[]})
            values["total"] += 1
            values["verified"] += bool(row["verified"])
            if row["ms"] is not None:
                values["times"].append(row["ms"])
            if row["exact"] is not None:
                values["exact"].append(bool(row["exact"]))
            if row["iterations"] is not None:
                values["steps"].append(row["iterations"])
        for values in scores.values():
            times = sorted(values.pop("times"))
            values["p95"] = times[math.ceil(.95*len(times))-1] if times else None
            steps = sorted(values.pop("steps"))
            if steps:
                values["median_iterations"] = median(steps)
            exact = values.pop("exact")
            if exact:
                values["canonical_exact"] = sum(exact)
        return scores

    @staticmethod
    def summary(record):
        return {key: value for key, value in record["edition"].items() if key != "cases"}

    def claim(self, seal, lease_seconds, model=None):
        now = time.time()
        with self.db(write=True) as db:
            suffix = " FOR UPDATE SKIP LOCKED" if self.dsn else ""
            filter_model = " AND model=?" if model else ""
            query = """SELECT ordinal,model FROM jobs
                WHERE seal=? AND (state='queued' OR (state='running' AND expires<=?))"""
            params = (seal,now,model) if model else (seal,now)
            row = self.execute(db, query+filter_model+" ORDER BY ordinal,model LIMIT 1"+suffix, params).fetchone()
            if not row:
                return None
            lease = uuid.uuid4().hex
            self.execute(db, """UPDATE jobs SET state='running',lease=?,expires=?
                WHERE seal=? AND ordinal=? AND model=?""",
                         (lease, now + lease_seconds, seal, row["ordinal"], row["model"]))
        return row["ordinal"], row["model"], lease

    def finish(self, seal, ordinal, model, lease, result):
        with self.db(write=True) as db:
            committed = self.execute(db, """UPDATE jobs SET state='complete',result=?,lease=NULL,expires=NULL
                WHERE seal=? AND ordinal=? AND model=? AND lease=? AND state='running'""",
                                     (canonical(result), seal, ordinal, model, lease))
        return committed.rowcount == 1

    def page(self, seal, limit=20, offset=0):
        with self.db() as db:
            rows = self.execute(db, """SELECT ordinal,model,state,result FROM jobs
                WHERE seal=? AND ordinal>=? AND ordinal<? ORDER BY ordinal,model""",
                                (seal, offset, offset+limit)).fetchall()
        return [{**dict(row), "result": json.loads(row["result"]) if row["result"] else None} for row in rows]

    def counts(self, seal):
        with self.db() as db:
            rows = self.execute(db, "SELECT state,count(*) AS n FROM jobs WHERE seal=? GROUP BY state", (seal,)).fetchall()
        return {row["state"]: row["n"] for row in rows}
