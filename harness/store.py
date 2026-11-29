"""Append-only event cursor and transactional terminal receipts in SQLite WAL."""
import json
import sqlite3
import time
from contextlib import contextmanager
from .tasks import STATE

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

    def save(self,r):
        with self.db() as c:
            data=json.dumps(r)
            c.execute("UPDATE runs SET receipt=? WHERE id=?",(data,r["id"]))
            c.execute("INSERT INTO feed(run,who,payload) VALUES(?,?,?)",(r["id"],r["identity"],data))

    def delivered(self,r):
        with self.db() as c:
            if not r["enrolled"]: return
            for event, fires in ((self.success_event,r["converted"]),(self.rescue_event,r["served"]=="rescue")):
                if fires:
                    data={"event":event,"identifier":r["identity"],"timestamp":int(time.time()*1000),
                          "metadata":{"experiment_id":r["experiment"],"run_id":r["id"]}}
                    c.execute("INSERT OR IGNORE INTO outbox(run,event,payload) VALUES(?,?,?)",(r["id"],event,json.dumps(data)))

    def recent(self,who,limit=32):
        with self.db() as c:
            rows=c.execute("SELECT receipt FROM runs WHERE who=? OR who GLOB 'sim-*' ORDER BY rowid DESC LIMIT ?",(who,limit)).fetchall()
        return [json.loads(r[0]) for r in rows]

    def events(self,after,who):
        with self.db() as c:
            rows=c.execute("SELECT seq,payload FROM feed WHERE seq>? AND (who=? OR who GLOB 'sim-*') ORDER BY seq LIMIT 80",(after,who)).fetchall()
        return rows
