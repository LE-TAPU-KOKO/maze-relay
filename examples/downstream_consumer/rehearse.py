"""Run native A/A and A/B for the separately cloned battery consumer."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

import httpx

from examples.flagged_consumer.rehearse import request, transition
from examples.same_device_cpu.study import wait_report
from harness.eval.contracts import Edition
from harness.eval.registry import Registry
from harness.eval.storage import Ledger
from harness.runtime import settings
from harness.tasks import STATE
from ops.native_eval import draft, traffic
from ops.platform import Platform


COUNT = 144
ROSTER = ["battery-threshold","battery-three-way"]


def edition(key, *, calibration):
    categories = [(3450,25,True,"accept"),(2750,24,True,"reject")]
    if not calibration:
        categories += [(3450,52,True,"inspect"),(3390,28,False,"reject")]
    cases = []
    for index in range(COUNT):
        voltage,temperature,insulation,reference = categories[index%len(categories)]
        cases.append({"id":f"sample-{index:03}","group":reference,
                      "input":{"sample":f"{key}-{index:03}","voltage_mv":voltage,
                               "temperature_c":temperature,"insulation_ok":insulation},
                      "expected":reference})
    return Edition(id=key,title=f"Battery inspection {key}",task="battery",verifier="battery-label-v1",
                   budget_ms=3000,source="Synthetic downstream inspection inputs",cases=cases,models=ROSTER)


def downstream_policy(client, registry, store):
    key = "battery-guard"
    unsealed = edition(key,calibration=False)
    workload = unsealed.model_copy(update={"cases":unsealed.cases[:4]})
    _, models = registry.select(workload)
    spec = draft(key,store.seal(workload,models))
    started = transition("start",key)
    healthy = request(client,key,"sample-000",200)
    manual = request(client,key,"sample-002",200)
    fenced = transition("quarantine",key)
    try:
        blocked = request(client,key,"sample-001",409)
    finally:
        restored = transition("restore",key)
    recovered = request(client,key,"sample-001",200)
    if (healthy["route"]!={"disposition":"accept"} or manual["served"]!="rescue"
            or manual["fallback"]!={"route":"manual-review"} or blocked["enrolled"]
            or "fenced before exposure" not in blocked["verdict"]
            or recovered["route"]!={"disposition":"reject"} or not recovered["enrolled"]):
        raise ValueError("Downstream containment or verifier policy failed")
    return {"native_id":spec["native_id"],"transitions":[started,fenced,restored],
            "requests":[healthy,manual,blocked,recovered]}


def verify():
    ctl = Platform()
    if ctl.operator["url"]!="http://flagsmith:8000":
        raise ValueError("Use a fresh, isolated Docker stack")
    module = Path("/consumer/adapter.py")
    code_digest = sha256(module.read_text(encoding="utf-8").encode()).hexdigest()
    repo_commit = Path("/consumer/source-commit.txt").read_text(encoding="utf-8").strip()
    registry, store = Registry(), Ledger()
    url = "http://relay:8787"
    receipts = {}
    with httpx.Client(base_url=url,timeout=12,trust_env=False,
                      headers={"Authorization":"Bearer "+settings()["sim_token"]}) as client:
        boot = client.get("/api/health").json()["boot"]
        for key,calibration in (("battery-aa",None),("battery-ab","battery-aa")):
            workload = edition(key,calibration=calibration is None)
            _, models = registry.select(workload)
            if any(model.digest!=code_digest for model in models):
                raise ValueError("Consumer registry differs from the checkout")
            seal = store.seal(workload,models)
            spec = draft(key,seal,calibration)
            started = transition("start",key)
            traffic(key,url)
            report = wait_report(key,ctl)
            closed = transition("close",key)
            receipts[key] = {"seal":seal,"native_id":spec["native_id"],"start":started,"close":closed,"report":report}
        policy = downstream_policy(client,registry,store)
        final = client.get("/api/health").json()["boot"]
    with sqlite3.connect(STATE/"runs.sqlite3") as db:
        rows = [json.loads(value) for value, in db.execute(
            "SELECT receipt FROM runs WHERE json_extract(receipt,'$.phase')='battery-ab'")]
    assignments = Counter((row["variant"],row["assigned"],row["served"]) for row in rows)
    candidate = [row for row in rows if row["variant"]=="candidate" and row["assigned"]==ROSTER[1]]
    if (len(rows)!=COUNT or final!=boot or any(row["boot"]!=boot or not row["enrolled"] for row in rows)
            or len(candidate)!=receipts["battery-ab"]["report"]["arms"]["candidate"]["exposures"]
            or not candidate or not all(row["converted"] and row["served"]==ROSTER[1] for row in candidate)
            or not any(row["served"]=="rescue" and row["assigned"]==ROSTER[0] for row in rows)):
        raise ValueError("Expected routed challenger inference and independent control fallbacks")
    return {"checkout_commit":repo_commit,"adapter_sha256":code_digest,"boot":boot,
            "source":"Consumer cloned into a sibling checkout and mounted read-only",
            "studies":receipts,"policy":policy,"assignments":[{"arm":arm,"assigned":actor,"served":served,"n":n}
                  for (arm,actor,served),n in sorted(assignments.items())],
            "candidate_canaries":[{key:row[key] for key in ("case","variant","assigned","served","verified","output","boot")}
                                  for row in candidate[:4]]}


if __name__=="__main__":
    print(json.dumps(verify(),separators=(",",":")))
