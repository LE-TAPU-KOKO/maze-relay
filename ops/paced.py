"""Seal, resume and inspect one simulated participant arrival per real 15-minute window."""
import argparse
import json
import os
import time
import uuid

import httpx

from harness.arrival_clock import PHASE, claim, connection, create, status
from harness.runtime import settings
from harness.studies import STUDIES, cases_for, schedule_digest
from harness.tasks import STATE
from .platform import atomic_json

STUDY = STUDIES[PHASE]


def plan_config(client, start):
    health = client.get("/api/health")
    health.raise_for_status()
    observed = health.json()
    return {"start_at": start, "seed": STUDY.seed, "horizon": STUDY.count,
            "deadline_s": observed["deadline_s"],
            "adapters": {key: observed["adapters"][key] for key in (STUDY.control, STUDY.candidate)}}


def initialize(client, start):
    cases = list(cases_for(PHASE, STUDY.count, STUDY.seed))
    selection = [case for case, _ in cases]
    config = plan_config(client, start)
    run = {"phase": PHASE, "count": STUDY.count, "seed": STUDY.seed, "split": STUDY.population,
           "adapters": config["adapters"], "deadline_s": config["deadline_s"],
           "schedule_sha256": schedule_digest(selection), "arrival": "simulated_15_minute_windows"}
    target = STATE / f"study-{PHASE}.json"
    if target.exists() and json.loads(target.read_text()) != run:
        raise ValueError("A different study already owns these identities")
    with connection() as db:
        create(db, config, STUDY.count)
    atomic_json(target, run)
    return status()


def dispatch(client, cases):
    with connection() as db:
        db.execute("UPDATE windows SET state='missed' WHERE state='queued' AND closes<=?", (time.time(),))
    gate = client.get("/api/operator/arrival-status")
    gate.raise_for_status()
    if not gate.json()["enabled"]:
        return False
    with connection() as db:
        window = claim(db, time.time())
    if not window:
        return False
    position = window["position"]
    case, board = cases[position]
    request_id = str(uuid.uuid5(uuid.NAMESPACE_URL, "maze-release/" + case["identity"]))
    payload = {"request_id": request_id, "simulated_user": case["identity"], "phase": PHASE,
               "mode": "serve", "grid": board}
    replay = window["state"] == "sending"
    try:
        if replay:
            # Recover only an existing receipt. A new attempt outside the window would change arrivals.
            response = client.get(f"/api/operator/arrival-receipt/{request_id}")
        elif time.time() < window["closes"]:
            response = client.post("/api/solve", json=payload)
        else:
            response = None
    except httpx.TransportError:
        return False
    if response is None:
        state, outcome = "missed", {}
    elif response.status_code == 202:
        return False
    elif response.status_code == 404 and replay:
        state, outcome = "missed", {}
    elif response.status_code == 429 and not replay and time.time() < window["closes"]:
        state, outcome = "queued", {}
    elif response.is_success:
        receipt = response.json()
        state = "accepted" if receipt.get("enrolled") and receipt.get("status") == "complete" else "unscored"
        outcome = {key: receipt.get(key) for key in ("puzzle", "assigned", "served", "variant", "reason", "ms")}
        outcome["arrived_at"] = receipt.get("created")
        outcome["dataset_row"] = case["row"]
    else:
        state, outcome = "rejected", {"status": response.status_code}
    with connection() as db:
        db.execute("UPDATE windows SET state=?, result=? WHERE position=?",
                   (state, json.dumps(outcome), position))
    print(json.dumps({"position": position, "state": state, **outcome}), flush=True)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init", "tick", "loop", "status", "export"])
    parser.add_argument("--base", default=os.getenv("RELAY_URL", "http://127.0.0.1:8787"))
    parser.add_argument("--start-at", type=float, help="UTC epoch seconds for window zero")
    parser.add_argument("--output", help="Sanitized JSON snapshot path")
    args = parser.parse_args()
    if args.action in {"status", "export"}:
        state = status(include_windows=args.action=="export")
        if args.action == "export":
            if not args.output:
                parser.error("provide --output")
            from pathlib import Path
            atomic_json(Path(args.output), state)
        print(json.dumps(state, indent=2))
        return
    with httpx.Client(base_url=args.base, timeout=75, trust_env=False,
                      headers={"Authorization": "Bearer " + settings()["sim_token"]}) as client:
        if args.action == "init":
            print(json.dumps(initialize(client, args.start_at if args.start_at is not None else time.time()), indent=2))
            return
        cases = list(cases_for(PHASE, STUDY.count, STUDY.seed))
        while True:
            state = status()
            if not (state["counts"].get("queued") or state["counts"].get("sending")):
                return
            try:
                dispatch(client, cases)
            except httpx.TransportError as error:
                print(json.dumps({"transient": type(error).__name__}), flush=True)
            if args.action == "tick":
                return
            time.sleep(5)


if __name__ == "__main__":
    main()
