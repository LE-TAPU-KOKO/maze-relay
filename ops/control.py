"""Publish redacted native Flagsmith state for the operator workbench."""
import argparse
from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path
import time

from harness.eval.native import registered
from harness.tasks import ROOT, STATE
from .platform import Platform, atomic_json, items
from .native_eval import summarize
from .report import summarize as summarize_maze

STATE_FILE = STATE / "control-projection.json"


def audits(name):
    path=STATE/name
    if not path.exists():
        return []
    result=[]
    for line in path.read_text(encoding="utf-8").splitlines()[-20:]:
        entry=json.loads(line)
        plan=entry["plan"]
        result.append({"time":entry["time"],"action":plan["action"],
                       "study":plan.get("study") or plan.get("phase"),"flag":plan["flag"],
                       "approved_digest":plan["approval"],"observed":{k:v for k,v in entry["observed"].items()
                                                                    if k in {"status","rollout","decision","enabled","rollout_decision"}}})
    return result


def guardrail_evidence():
    source=ROOT/"evidence"/"safety-drill.json"
    if not source.exists():
        return None
    drill=json.loads(source.read_text(encoding="utf-8"))
    return {"source":"Recorded self-hosted Flagsmith drill","same_boot":drill["same_boot"],
            "mutations":drill["mutations"],"requests":[{key:row.get(key) for key in
            ("case","http","assigned","served","reason","traffic","ms")} for row in drill["requests"]]}


def snapshot():
    ctl=Platform()
    experiments=items(ctl.api("experiments/"))
    warehouse=items(ctl.api("warehouse-connections/"))
    native={str(entry["id"]):entry for entry in experiments}
    manifest_path=STATE/"platform.json"
    legacy=json.loads(manifest_path.read_text())["phases"] if manifest_path.exists() else {}
    studies=[]
    for key,spec in {**legacy,**registered()}.items():
        listed=native.get(str(spec.get("native_id",spec.get("id"))))
        if not listed:
            continue
        exp=ctl.api(f"experiments/{listed['id']}/",projection="{id,name,status,updated_at,experiment_rollout,rollout_decision}")
        rollout=exp.get("experiment_rollout") or {}
        report=None
        if "task" in spec:
            report=summarize(key,ctl)
        elif exp["status"] in {"running", "completed"} and (STATE/f"study-{key}.json").exists():
            try:
                data=summarize_maze(key,publish=False)
            except (RuntimeError, ValueError):
                pass  # The processor may not have built the first native scorecard yet.
            else:
                report={"counts_reconciled":data["counts_reconciled"],"as_of":data["as_of"],"arms":data["arms"],
                        "bayesian":{"chance_to_win":data["probability"],"ci_low":data["ci"][0],"ci_high":data["ci"][1]}}
        studies.append({"key":key,"id":exp["id"],"title":exp["name"],"flag":spec["flag"],"task":spec.get("task","maze"),
                        "status":exp["status"],"decision":exp.get("rollout_decision"),"updated_at":exp.get("updated_at"),
                        "rollout":rollout.get("rollout_percentage"),"report":report})
    return {"captured_at":datetime.now(UTC).isoformat(),"source":"Native Flagsmith CLI v2",
            "environment":hashlib.sha256(ctl.sdk["key"].encode()).hexdigest()[:12],
            "warehouse":[{"type":x["warehouse_type"],"status":x["status"]} for x in warehouse],
            "studies":studies,"guardrails":guardrail_evidence(),"audit":sorted(audits("operator-audit.jsonl")+audits("eval-native-audit.jsonl"),key=lambda x:x["time"],reverse=True)[:15]}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=STATE_FILE)
    parser.add_argument("--interval",type=int)
    args=parser.parse_args()
    if args.interval is not None and args.interval < 15:
        parser.error("Projection interval must be at least 15 seconds")
    while True:
        data=snapshot()
        if args.output!=STATE_FILE:
            data={key:data[key] for key in ("source","captured_at","warehouse","studies","guardrails")}
        atomic_json(args.output,data)
        print(json.dumps({"studies":len(data["studies"]),"captured_at":data["captured_at"]}),flush=True)
        if args.interval is None:
            break
        time.sleep(args.interval)
