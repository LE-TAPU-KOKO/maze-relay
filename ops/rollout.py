"""Preview a Flagsmith change and apply only its current reviewed digest."""
import argparse
import hashlib
import hmac
import json
import time

from .platform import Platform, atomic_json
from harness.tasks import STATE
from harness.arrival_clock import PHASE as PACED_PHASE, WINDOW_SECONDS
from harness.studies import STUDIES, LEGACY, schedule_for, schedule_digest

ACTIONS = ("start","control","promote","quarantine","release","kill","resume","rollback","pause-traffic","resume-traffic")


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def environment_default(ctl, feature):
    path=f"api/__future__/environments/{ctl.sdk['key']}/features/{feature}/"
    return ctl.cli("api",path,projection=".environment_default")


def plan(action,phase,ctl=None):
    ctl=ctl or Platform()
    manifest=json.loads((STATE/"platform.json").read_text())
    spec=manifest["phases"][phase]
    flag=spec["flag"]
    experiment=ctl.api(f"experiments/{spec['id']}/")
    before=experiment["status"]
    updated=experiment.get("updated_at")
    if action=="start":
        rollout=experiment["experiment_rollout"]
        if before not in {"created","running"} or rollout["rollout_percentage"]!=0:
            raise ValueError("An unopened experiment is required")
        warehouse=ctl.api("warehouse-connections/",projection="[.[].status]")
        if "connected" not in warehouse:
            raise ValueError("A connected warehouse is required")
        options=ctl.cli("feature","variant","list",flag)
        if not options or any(not option.get("key") for option in options):
            raise ValueError("Every variation needs a stable key")
        if phase!="aa":
            gate=STATE/"aa-gate.json"
            result=json.loads(gate.read_text()) if gate.exists() else {}
            aa=manifest["phases"]["aa"]["id"]
            if not result.get("pass") or result.get("experiment")!=aa:
                raise ValueError("A/A reconciliation required")
            calibration=ctl.api(f"experiments/{aa}/",projection="{status,rollout_decision}")
            if calibration!={"status":"completed","rollout_decision":"control"}:
                raise ValueError("Complete the calibrated A/A at control before starting a comparative experiment")
        payload={**spec["rollout"],"rollout_percentage":100}
        payload.pop("audience",None)
        after="100% of the configured audience, split 50/50"
        proof={"native_rollout":digest(rollout),"keyed_options":digest(options)}
        if phase not in LEGACY:
            study=STUDIES[phase]
            proof["workload"]={"count":study.count,"seed":study.seed,"population":study.population,
                               "sha256":schedule_digest(schedule_for(phase,study.count,study.seed))}
        if phase==PACED_PHASE:
            proof["arrival"]={"source":"simulated","window_seconds":WINDOW_SECONDS}
    elif action in {"control","promote"}:
        if before!="running":
            raise ValueError("Experiment is not running")
        if action=="promote":
            if phase!="ab":
                raise ValueError("Research decisions do not change the serving flag")
            report=json.loads((STATE/"public-report.json").read_text())
            if report.get("recommendation")!="promote" or report.get("experiment")!=spec["id"]:
                raise ValueError("Evidence does not support promotion")
            proof={"report":digest(report),"as_of":report["as_of"]}
            after="complete at candidate"
            payload={"rollout_decision":"variant","rollout_variant":spec["variant_id"]}
        else:
            proof={}
            if phase not in LEGACY:
                report_path=STATE/"research"/(phase+".json")
                if not report_path.exists():
                    raise ValueError("Publish a reconciled research report before completion")
                report=json.loads(report_path.read_text())
                if not report.get("counts_reconciled") or report.get("experiment")!=spec["id"]:
                    raise ValueError("Research evidence is incomplete")
                proof={"report":digest(report)}
            after="complete at control"
            payload={"rollout_decision":"control"}
    elif action=="rollback":
        if phase!="ab" or before!="completed" or experiment["rollout_decision"]!="variant":
            raise ValueError("Rollback applies to a completed A/B candidate rollout")
        feature=ctl.cli("feature","get",flag,projection=".id")
        old=environment_default(ctl,feature)
        candidate=next((v for v in old["variants"] if v["id"]==spec["variant_id"]),None)
        if not old["enabled"] or candidate is None or candidate["weight"]!=100:
            raise ValueError("The candidate is no longer the active default")
        control=spec["rollout"]["feature_state_value"]["value"]
        proof={"environment_default":digest(old)}
        after=f"restore {control} default"
        payload={"value":control,"candidate":candidate["id"],"feature":feature}
    else:
        if action in {"pause-traffic","resume-traffic"}:
            if phase!=PACED_PHASE:
                raise ValueError("Arrival controls apply to paper-traffic")
            flag="synthetic_arrivals"
        else:
            flag="solver_emergency_stop" if action in {"kill","resume"} else "solver_safe_mode"
        segment=manifest["segments"]["shifted"] if flag=="solver_safe_mode" else None
        target=[] if segment is None else ["--segment",str(segment)]
        try:
            state=ctl.cli("flag","get",flag,*target,projection="{feature,enabled,value,priority}")
        except RuntimeError as error:
            if "no override" not in str(error).lower() and "404" not in str(error):raise
            state={"enabled":False}
        before=state
        updated=None
        after=action in {"kill","quarantine","resume-traffic"}
        payload={"segment":segment,"enabled":after}
        proof={}
    result={"action":action,"phase":phase,"flag":flag,"experiment":spec["id"],"project":ctl.operator["project"],
            "environment_hash":hashlib.sha256(ctl.sdk["key"].encode()).hexdigest()[:12],
            "origin":ctl.operator["url"],"before":before,"updated":updated,"after":after,
            "payload":payload,"preconditions":proof}
    result["approval"]=digest(result)[:16]
    return result


def apply(action,phase,approval):
    ctl=Platform()
    proposed=plan(action,phase,ctl)
    if not hmac.compare_digest(approval,proposed["approval"]):
        raise ValueError("Approval is missing or stale; request the current plan")
    base=f"experiments/{proposed['experiment']}/"
    payload=proposed["payload"]
    flag=proposed["flag"]
    if action=="start":
        if proposed["before"]=="created":
            ctl.api(base+"start/","POST")
        ctl.api(base+"rollout/","PATCH",payload)
        result=ctl.api(base,projection="{status,rollout:.experiment_rollout.rollout_percentage}")
        if result!={"status":"running","rollout":payload["rollout_percentage"]}:
            raise RuntimeError("Native rollout readback differs from the reviewed start")
    elif action in {"control","promote"}:
        ctl.api(base+"complete/","POST",payload)
        result=ctl.api(base,projection="{status,rollout_decision}")
        if result!={"status":"completed","rollout_decision":payload["rollout_decision"]}:
            raise RuntimeError("Native completion readback differs from the reviewed change")
    elif action=="rollback":
        ctl.cli("flag","update",flag,"--value",payload["value"],"--weight",str(payload["candidate"])+"=0")
        setting=environment_default(ctl,payload["feature"])
        if (not setting["enabled"] or setting["value"]["value"]!=payload["value"]
                or any(v["weight"]!=0 for v in setting["variants"])):
            raise RuntimeError("Rollback readback differs from the reviewed change")
        result=setting
    else:
        target=[] if payload["segment"] is None else ["--segment",str(payload["segment"])]
        ctl.cli("flag","update",flag,*target,"--enable" if payload["enabled"] else "--disable")
        result=ctl.cli("flag","get",flag,*target,projection="{feature,enabled}")
        if result["enabled"]!=payload["enabled"]:
            raise RuntimeError("Flag readback differs from the reviewed change")
    if action in {"control","promote","rollback"}:
        atomic_json(STATE/("release-"+phase+".json"),{"experiment":proposed["experiment"],
                    "status":result.get("status","completed"),"decision":result.get("rollout_decision","rollback"),
                    "feature":flag,"time":time.time()})
    receipt={"time":time.time(),"plan":proposed,"observed":result,"cli_calls":ctl.calls,"stdout_bytes":ctl.bytes}
    with (STATE/"operator-audit.jsonl").open("a",encoding="utf-8") as stream:
        stream.write(json.dumps(receipt)+"\n")
    return receipt


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=ACTIONS)
    parser.add_argument("--phase",choices=sorted(STUDIES),default="ab")
    parser.add_argument("--approve")
    args=parser.parse_args()
    print(json.dumps(apply(args.action,args.phase,args.approve) if args.approve else plan(args.action,args.phase),indent=2))
