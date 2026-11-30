"""Read runtime state or send bounded fixture traffic to two disposable studies."""
import argparse
import json
from time import time

import httpx

from harness.eval.native import registered
from harness.eval.storage import Ledger
from harness.runtime import settings
from ops.incident_agent import inspect


def measure(relay, affected, unaffected, *, slot=None):
    if not all(key.startswith("audit-") for key in (affected,unaffected)) or affected==unaffected:
        raise ValueError("Supply two distinct disposable audit-* studies")
    specs = registered()
    with httpx.Client(base_url=relay,timeout=12,trust_env=False,
                      headers={"Authorization":"Bearer "+settings()["sim_token"]}) as client:
        before = client.get("/api/health")
        before.raise_for_status()
        live = inspect([affected,unaffected],registry=specs)
        result = {"boot":before.json()["boot"],"live":live,"requests":[]}
        if slot is not None:
            for target in live["studies"]:
                study = target["study"]
                entry = Ledger().get(specs[study]["seal"])["edition"]
                if not 0<=slot<len(entry["cases"]):
                    raise ValueError("Use an unused fixture index in both sealed studies")
                selected = entry["cases"][slot]["id"]
                response = client.post("/api/eval/serve",json={"study":study,"case":selected})
                body = response.json()
                expected = 409 if target["quarantined"] else 200
                if response.status_code!=expected:
                    raise RuntimeError(f"Unexpected HTTP result {response.status_code} for {study}")
                reason = body.get("reason",body.get("detail"))
                if expected==409 and reason!="Protected cohort is fenced before exposure":
                    raise RuntimeError("Native quarantine did not cause the denial")
                result["requests"].append({"study":study,"fixture":selected,"http":response.status_code,
                    "exposure":body.get("enrolled",False),"verified":body.get("verified"),"outcome":reason})
        after = client.get("/api/health")
        after.raise_for_status()
        if after.json()["boot"]!=result["boot"]:
            raise RuntimeError("Relay boot changed during the probe")
        result["observed_at"] = time()
        return result


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",default="http://relay:8787")
    parser.add_argument("--affected",default="audit-edge")
    parser.add_argument("--unaffected",default="audit-control")
    parser.add_argument("--slot",type=int,help="Use a different sealed fixture index for each stage")
    args = parser.parse_args()
    print(json.dumps(measure(args.base,args.affected,args.unaffected,slot=args.slot),separators=(",",":")))
