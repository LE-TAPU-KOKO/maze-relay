"""Durable schedule for clearly labeled synthetic requests in fixed arrival windows."""
import hashlib
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from time import time

from .tasks import STATE

PHASE = "paper-traffic"
WINDOW_SECONDS = 900
PUBLIC_OUTCOME = ("puzzle", "assigned", "served", "variant", "reason", "ms", "arrived_at", "dataset_row", "status")


def offset_for(seed, position, seconds=WINDOW_SECONDS):
    value = hashlib.sha256(f"{seed}/arrival/{position}".encode()).digest()
    # Leave time for the relay to accept a bounded retry near the end of a window.
    return 15 + int.from_bytes(value[:8], "big") % (seconds - 45)


def path():
    return STATE / f"arrivals-{PHASE}.sqlite3"


@contextmanager
def connection(file=None, *, read_only=False):
    file = file or path()
    uri = Path(file).resolve().as_uri()
    db = sqlite3.connect(uri + ("?mode=ro" if read_only else ""), uri=True, timeout=5)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def create(db, config, count):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS schedule (id INTEGER PRIMARY KEY CHECK(id=1), config TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS windows (
            position INTEGER PRIMARY KEY, due REAL NOT NULL, closes REAL NOT NULL, state TEXT NOT NULL,
            claimed REAL, result TEXT
        );
    """)
    db.execute("BEGIN IMMEDIATE")
    saved = db.execute("SELECT config FROM schedule WHERE id=1").fetchone()
    if saved:
        if json.loads(saved["config"]) != config:
            raise ValueError("The running arrival schedule is already sealed")
        return
    db.execute("INSERT INTO schedule VALUES(1,?)", (json.dumps(config, sort_keys=True),))
    start, seed = config["start_at"], config["seed"]
    db.executemany("INSERT INTO windows(position,due,closes,state) VALUES(?,?,?,?)", (
        (i, start + i * WINDOW_SECONDS + offset_for(seed, i), start + (i + 1) * WINDOW_SECONDS, "queued")
        for i in range(count)
    ))


def claim(db, now):
    db.execute("BEGIN IMMEDIATE")
    db.execute("UPDATE windows SET state='missed' WHERE state='queued' AND closes<=?", (now,))
    window = db.execute(
        "SELECT * FROM windows WHERE (state='queued' AND due<=?) OR (state='sending' AND claimed<=?) "
        "ORDER BY position LIMIT 1", (now, now-120)
    ).fetchone()
    if window:
        db.execute("UPDATE windows SET state='sending',claimed=? WHERE position=?", (now, window["position"]))
    return window


def public_window(row):
    outcome = json.loads(row["result"]) if row["result"] else {}
    return {key:row[key] for key in ("position","due","closes","state")} | {
        key:outcome[key] for key in PUBLIC_OUTCOME if key in outcome}


def status(file=None, *, include_windows=False):
    file = file or path()
    summary = {"phase": PHASE, "source": "simulated", "window_seconds": WINDOW_SECONDS,
               "snapshot_at": time(), "counts": {}, "recent": [], "next_at": None}
    if not file.exists():
        return summary
    with connection(file, read_only=True) as db:
        summary["counts"] = dict(db.execute("SELECT state, count(*) FROM windows GROUP BY state").fetchall())
        summary["next_at"] = db.execute("SELECT min(due) FROM windows WHERE state='queued'").fetchone()[0]
        summary["recent"] = [public_window(row) for row in db.execute(
            "SELECT * FROM windows WHERE state!='queued' ORDER BY position DESC LIMIT 8")]
        if include_windows and not any(summary["counts"].get(state) for state in ("queued","sending")):
            summary["windows"] = [public_window(row) for row in db.execute("SELECT * FROM windows ORDER BY position")]
    return summary
