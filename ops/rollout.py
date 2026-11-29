"""Review an exact Flagsmith change, then apply its precondition-bound approval."""
import argparse
import hashlib
import json
import os
import time
from pathlib import Path

from .platform import Platform, atomic_json
from harness.tasks import STATE

def plan(action,phase):
    ctl=Platform()
    manifest=json.loads((STATE/"platform.json").read_text())
    spec=manifest["phases"][phase]
    experiment=ctl.api(f"experiments/{spec['id']}/")
    flag=spec["flag"]
    if action=="start":
        if experiment["status"] not in {"created","running"}: raise ValueError("Experiment cannot start")
        if experiment["experiment_rollout"]["rollout_percentage"]!=0: raise ValueError("Rollout already open")
        if phase=="ab":
            calibration=STATE/"aa-gate.json"
            if not calibration.exists() or not json.loads(calibration.read_text()).get("pass"): raise ValueError("A/A reconciliation required")
        after="100% of the registered local pilot, split 50/50"
    elif action in {"control","promote"}:
        if experiment["status"]!="running":raise ValueError("Experiment is not running")
        if action=="promote":
            report=json.loads((STATE/"public-report.json").read_text())
            if report.get("recommendation")!="promote" or report.get("experiment")!=spec["id"]:raise ValueError("Evidence does not support promotion")
        after="complete at "+("control" if action=="control" else "candidate")
    else:
        flag="solver_emergency_stop" if action in {"kill","resume"} else "solver_safe_mode"
        target=[] if flag=="solver_emergency_stop" else ["--segment",str(manifest["segments"]["shifted"])]
        try: state=ctl.cli("flag","get",flag,*target)
        except RuntimeError as error:
            if "override" not in str(error).lower() and "404" not in str(error):raise
            state={"enabled":False}
        after=action in {"kill","quarantine"}
        experiment={"id":spec["id"],"status":state,"updated_at":None}
    data={"action":action,"phase":phase,"flag":flag,"experiment":spec["id"],"project":ctl.operator["project"],
          "environment_hash":hashlib.sha256(ctl.sdk["key"].encode()).hexdigest()[:12],"origin":ctl.operator["url"],
          "before":experiment["status"],"updated":experiment.get("updated_at"),"after":after}
    data["approval"]=hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()[:16]
    return data


def apply(action,phase,approval):
    proposed=plan(action,phase)
    if approval!=proposed["approval"]:raise ValueError("Approval is missing or stale; request the current plan")
    ctl=Platform()
    manifest=json.loads((STATE/"platform.json").read_text())
    spec=manifest["phases"][phase];base=f"experiments/{spec['id']}/"
    if action=="start":
        if proposed["before"]=="created":ctl.api(base+"start/","POST")
        body={**spec["rollout"],"rollout_percentage":100};body.pop("audience",None)
        ctl.api(base+"rollout/","PATCH",body)
        result=ctl.api(base,projection="{status,rollout:.experiment_rollout.rollout_percentage}")
    elif action in {"control","promote"}:
        body={"rollout_decision":"control"} if action=="control" else {"rollout_decision":"variant","rollout_variant":spec["variant_id"]}
        ctl.api(base+"complete/","POST",body)
        result=ctl.api(base,projection="{status,rollout_decision}")
    else:
        target=[] if action in {"kill","resume"} else ["--segment",str(manifest["segments"]["shifted"])]
        ctl.cli("flag","update",proposed["flag"],*target,"--enable" if proposed["after"] else "--disable")
        result=ctl.cli("flag","get",proposed["flag"],*target,projection="{feature,enabled}")
    if action in {"control","promote"}:
        atomic_json(STATE/("release-"+phase+".json"),{"experiment":spec["id"],"status":result["status"],
                   "decision":result["rollout_decision"],"feature":spec["flag"],"time":time.time()})
    receipt={"time":time.time(),"plan":proposed,"observed":result,"cli_calls":ctl.calls,"stdout_bytes":ctl.bytes}
    with (STATE/"operator-audit.jsonl").open("a",encoding="utf-8") as f:f.write(json.dumps(receipt)+"\n")
    return receipt


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["start","control","promote","quarantine","release","kill","resume"])
    parser.add_argument("--phase",choices=["aa","ab"],default="ab")
    parser.add_argument("--approve")
    args=parser.parse_args()
    print(json.dumps(apply(args.action,args.phase,args.approve) if args.approve else plan(args.action,args.phase),indent=2))
