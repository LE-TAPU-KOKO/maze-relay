"""Append-only event cursor and transactional terminal receipts in SQLite WAL."""
from collections import Counter
import json
import sqlite3
import time
from contextlib import contextmanager
from .tasks import STATE

def participant_scope(column):
    return f"(who=? OR (who GLOB 'sim-*' AND COALESCE(json_extract({column},'$.phase'),'ab')='ab' AND COALESCE(json_extract({column},'$.intent'),'study')='study'))"


class Ledger:
    def __init__(self, path=None, success_event="maze_verified_in_budget", rescue_event="solver_rescue_used"):
        self.success_event, self.rescue_event = success_event, rescue_event
        STATE.mkdir(parents=True,exist_ok=True)
        self.path = path or STATE/"runs.sqlite3"
        with self.db() as c:
            c.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, who TEXT, fingerprint TEXT, receipt TEXT);
                CREATE INDEX IF NOT EXISTS runs_who ON runs(who);
                CREATE TABLE IF NOT EXISTS trials(experiment TEXT,who TEXT,run TEXT,PRIMARY KEY(experiment,who));
                CREATE TABLE IF NOT EXISTS feed(seq INTEGER PRIMARY KEY AUTOINCREMENT, run TEXT, who TEXT, payload TEXT);
                CREATE TABLE IF NOT EXISTS outbox(run TEXT, event TEXT, payload TEXT, sent INTEGER DEFAULT 0,PRIMARY KEY(run,event));
            """)
            # With one ASGI process, only an interrupted previous boot can leave these.
            for row in c.execute("SELECT id,receipt FROM runs WHERE json_extract(receipt,'$.status')='running'").fetchall():
                r = json.loads(row[1]); r.update(status="interrupted",reason="service_restart")
                c.execute("UPDATE runs SET receipt=? WHERE id=?",(json.dumps(r),row[0]))

    @contextmanager
    def db(self):
        c=sqlite3.connect(self.path,timeout=10)
        try:
            with c: yield c
        finally: c.close()

    def begin(self, r, fingerprint):
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT who,fingerprint,receipt FROM runs WHERE id=?",(r["id"],)).fetchone()
            if row:
                if row[:2] != (r["identity"],fingerprint): raise ValueError("Request ID already used")
                return json.loads(row[2])
            c.execute("INSERT INTO runs VALUES(?,?,?,?)",(r["id"],r["identity"],fingerprint,json.dumps(r)))
        return None

    def first(self, experiment, who, run):
        with self.db() as c:
            return c.execute("INSERT OR IGNORE INTO trials VALUES(?,?,?)",(experiment,who,run)).rowcount == 1

    def save(self, receipt, *, final=False):
        with self.db() as connection:
            data = json.dumps(receipt)
            connection.execute("UPDATE runs SET receipt=? WHERE id=?", (data, receipt["id"]))
            connection.execute("INSERT INTO feed(run,who,payload) VALUES(?,?,?)",
                               (receipt["id"], receipt["identity"], data))
            if final:
                self._queue_outcomes(connection, receipt)

    def delivered(self, receipt):
        # Replays also recover terminal receipts written by earlier service versions.
        with self.db() as connection:
            self._queue_outcomes(connection, receipt)

    def _queue_outcomes(self, connection, receipt):
        if not receipt["enrolled"] or receipt["status"] != "complete":
            return
        success,rescue = (("eval_verified_in_budget","eval_safe_fallback") if receipt.get("task")
                          else (self.success_event,self.rescue_event))
        outcomes = ((success, receipt["converted"]), (rescue, receipt["served"] == "rescue"))
        for event, observed in outcomes:
            if observed:
                payload = {"event": event, "identifier": receipt["identity"], "timestamp": int(time.time() * 1000),
                           "metadata": {"experiment_id": receipt["experiment"], "run_id": receipt["id"]}}
                connection.execute("INSERT OR IGNORE INTO outbox(run,event,payload) VALUES(?,?,?)",
                                   (receipt["id"], event, json.dumps(payload)))

    def telemetry(self, boot, limit=60):
        with self.db() as connection:
            rows=connection.execute("""
                SELECT receipt FROM runs
                WHERE json_extract(receipt,'$.boot')=?
                  AND json_extract(receipt,'$.status')='complete'
                  AND json_extract(receipt,'$.mode') IN ('serve','shadow')
                  AND COALESCE(json_extract(receipt,'$.intent'),'study')='study'
                ORDER BY rowid DESC LIMIT ?
            """,(boot,limit)).fetchall()
            pending,oldest=connection.execute("""
                SELECT COUNT(*),MIN(json_extract(payload,'$.timestamp')) FROM outbox WHERE sent=0
            """).fetchone()
        cohorts={}
        for raw, in rows:
            receipt=json.loads(raw)
            group=cohorts.setdefault(receipt["traffic"],{"requests":0,"rescues":0,"reasons":Counter()})
            group["requests"]+=1
            if receipt["served"]=="rescue":
                group["rescues"]+=1
                group["reasons"][receipt["reason"]]+=1
        return {"sample":len(rows),"cohorts":cohorts,"pending_events":pending,
                "oldest_pending_ms":max(0,int(time.time()*1000)-oldest) if oldest is not None else None}

    def recent(self,who,limit=32):
        with self.db() as c:
            rows=c.execute(f"SELECT receipt FROM runs WHERE {participant_scope('receipt')} ORDER BY rowid DESC LIMIT ?",(who,limit)).fetchall()
        return [json.loads(r[0]) for r in rows]

    def events(self,after,who):
        with self.db() as c:
            rows=c.execute(f"SELECT seq,payload FROM feed WHERE seq>? AND {participant_scope('payload')} ORDER BY seq LIMIT 80",(after,who)).fetchall()
        return rows
