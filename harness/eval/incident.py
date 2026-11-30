"""Bounded telemetry from terminal, enrolled verifier receipts on the active boot."""
from collections import Counter
import json
from time import time


WINDOW_SECONDS = 900
SAMPLE_PER_COHORT = 12
MIN_REQUESTS = 4


def telemetry(db, boot, scopes, *, now=None):
    cutoff = (time() if now is None else now)-WINDOW_SECONDS
    by_cohort = {}
    for study, native_id in scopes.items():
        rows = db.execute("""
            SELECT receipt FROM runs
            WHERE json_extract(receipt,'$.boot')=?
              AND json_extract(receipt,'$.phase')=?
              AND json_extract(receipt,'$.experiment')=?
              AND json_extract(receipt,'$.created')>=?
              AND json_extract(receipt,'$.enrolled')=1
              AND json_extract(receipt,'$.mode')='serve'
              AND json_extract(receipt,'$.status')='complete'
            ORDER BY rowid DESC LIMIT ?
        """,(boot,study,native_id,cutoff,SAMPLE_PER_COHORT)).fetchall()
        observations = [json.loads(row[0]) for row in rows]
        failures = [item for item in observations if item["verified"] is False]
        by_cohort[study] = {"native_id":native_id,"requests":len(observations),
                            "verified":len(observations)-len(failures),
                            "failures":dict(Counter(item["reason"] for item in failures))}
    return {"boot":boot,"window_seconds":WINDOW_SECONDS,"cohorts":by_cohort}


def affected_cohort(snapshot):
    cohorts = snapshot["cohorts"]
    if len(cohorts)!=2 or any(row["requests"]<MIN_REQUESTS for row in cohorts.values()):
        return None
    degraded = [key for key,row in cohorts.items()
                if row["requests"]-row["verified"]>=2 and row["verified"]/row["requests"]<=.5]
    if len(degraded)!=1:
        return None
    control = next(row for key,row in cohorts.items() if key!=degraded[0])
    return degraded[0] if control["verified"]==control["requests"] else None
