"""Verify a registry-mounted consumer through real Flagsmith and the relay."""
import hashlib
import json
from pathlib import Path
from time import monotonic, sleep

import httpx

from harness.eval.contracts import Edition
from harness.eval.registry import Registry
from harness.eval.storage import Ledger
from harness.runtime import settings
from ops.native_eval import apply, draft, plan


def request(client, study, case, expected):
    response = client.post("/api/eval/serve",json={"study":study,"case":case})
    body = response.json()
    if response.status_code!=expected:
        raise RuntimeError(f"Dispatch case {case} returned HTTP {response.status_code}")
    return {"case":case,"http":response.status_code,"enrolled":body.get("enrolled",False),
            "assigned":body.get("assigned"),"served":body.get("served"),"verified":body.get("verified"),
            "verdict":body.get("reason",body.get("detail")),"fallback":body.get("fallback"),
            "route":body.get("output")}


def transition(action, study):
    preview = plan(action,study)
    result = apply(action,study,preview["approval"],actor="isolated-external-consumer-fixture")
    return {"action":action,"approval":preview["approval"],"observed":result["observed"]}


def worker_readback(ledger, seal):
    deadline = monotonic()+50
    counts = ledger.counts(seal)
    while counts!={"complete":6} and monotonic()<deadline:
        sleep(.5)
        counts = ledger.counts(seal)
    scores = ledger.scores(seal)
    if counts!={"complete":6} or {key:score["verified"] for key,score in scores.items()}!={"dispatch-v1":2,"dispatch-v2":3}:
        raise RuntimeError("Background worker did not complete the expected sealed case matrix")
    return {"counts":counts,"verified":{key:score["verified"] for key,score in scores.items()}}


def verify():
    module = Path("/consumer/external_dispatch.py")
    if not module.is_file():
        raise ValueError("Run this recipe with the isolated external consumer Compose overlay")
    code_digest = hashlib.sha256(module.read_text(encoding="utf-8").encode()).hexdigest()
    registry = Registry()
    edition = Edition.model_validate({
        "task":"dispatch","id":"dispatch-smoke","title":"External dispatch consumer smoke",
        "budget_ms":3000,"verifier":"dispatch-label-v1","visibility":"private","source":"Synthetic example requests",
        "models":["dispatch-v1","dispatch-v2"],"cases":[
            {"id":"priority-case","input":"express:domestic","expected":"priority"},
            {"id":"manual-case","input":"express:remote","expected":"manual"},
            {"id":"quiet-case","input":"standard:domestic","expected":"batch"},
        ],
    })
    _, models = registry.select(edition)
    if any(model.digest!=code_digest for model in models):
        raise ValueError("Mounted adapter code differs from the registered revisions")
    with httpx.Client(base_url="http://relay:8787",headers={"Authorization":"Bearer "+settings()["sim_token"]},
                      timeout=12,trust_env=False) as client:
        initial_health = client.get("/api/health")
        initial_health.raise_for_status()
        ledger = Ledger()
        study = "dispatch-smoke"
        seal = ledger.seal(edition,models)
        spec = draft(study,seal)
        opened = transition("start",study)
        verified = request(client,study,"priority-case",200)
        fallback = request(client,study,"manual-case",200)
        assert verified["enrolled"] and verified["verified"] and verified["served"]=="dispatch-v1"
        assert verified["route"]=={"queue":"priority"}
        assert fallback["enrolled"] and fallback["served"]=="rescue"
        assert fallback["verified"] is False and fallback["fallback"]=={"route":"manual-review"}
        quarantined = transition("quarantine",study)
        try:
            blocked = request(client,study,"quiet-case",409)
            assert not blocked["enrolled"] and "fenced" in blocked["verdict"]
        finally:
            restored = transition("restore",study)
        resolved = request(client,study,"quiet-case",200)
        assert resolved["enrolled"] and resolved["verified"] and resolved["route"]=={"queue":"batch"}
        final_health = client.get("/api/health")
        final_health.raise_for_status()
        assert initial_health.json()["boot"]==final_health.json()["boot"]
        return {"source":"Self-hosted Flagsmith and external dispatch adapter mounted via Compose",
                "native_id":spec["native_id"],"cohort":study,"seal":seal,"adapter_sha256":code_digest,
                "same_boot":True,"transitions":[opened,quarantined,restored],"worker":worker_readback(ledger,seal),
                "requests":[verified,fallback,blocked,resolved]}


if __name__=="__main__":
    print(json.dumps(verify(),separators=(",",":")))
