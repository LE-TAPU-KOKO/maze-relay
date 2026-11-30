"""Provision and operate native Flagsmith studies for any compatible sealed task."""
import argparse
from collections import Counter
import hashlib
import hmac
import json
import math
from pathlib import Path
import sqlite3
import time

import httpx

from harness.eval.native import STUDIES, registered, study_id
from harness.eval.storage import Ledger
from harness.runtime import settings
from harness.tasks import STATE
from .platform import Platform, atomic_json, feature, items, option, rules_segment
from .rollout import digest

PRIMARY = "eval_verified_in_budget"
RESCUE = "eval_safe_fallback"
REVIEWED_ACTIONS = ("start", "close", "quarantine", "restore")


def metric(control,name,direction):
    existing = next((value for value in items(control.api("experiment-metrics/")) if value["name"] == name),None)
    return existing or control.api("experiment-metrics/","POST",{
        "name":name,"aggregation":"occurrence","direction":direction,"definition":{"version":1,"event":name}
    })


def draft(key, seal, calibration=None):
    working = registered()
    record = Ledger().get(seal)
    if not record:
        raise ValueError("Seal an edition before drafting an experiment")
    edition = record["edition"]
    keys = edition["models"]
    if len(keys) != 2 or not all(record["models"][model]["release_eligible"] for model in keys):
        raise ValueError("Native studies need exactly two release-eligible model revisions")
    if calibration and (calibration not in working or working[calibration]["task"] != edition["task"]
                        or working[calibration]["kind"] != "aa"):
        raise ValueError("Use an A/A calibration from the same task")
    if calibration:
        control_edition = Ledger().get(working[calibration]["seal"])["edition"]
        if {digest(row["input"]) for row in control_edition["cases"]} & {digest(row["input"]) for row in edition["cases"]}:
            raise ValueError("Study and calibration must have disjoint input cases")
    old = working.get(key)
    if old:
        if (old["seal"],old["calibration"]) != (seal,calibration):
            raise ValueError("Study already binds a different sealed edition")
        return old
    controller = Platform()
    name = "eval_" + key.replace("-","_")
    native = feature(controller,name,keys[0],True)
    variant = option(controller,name,"candidate",keys[1] if calibration else keys[0])
    segment = rules_segment(controller,"Eval cohort " + key,{"type":"ALL","conditions":[
        {"operator":"EQUAL","property":"member","value":"yes"},
        {"operator":"EQUAL","property":"eval_study","value":key}],"rules":[]})
    feature(controller,"eval_safe_route")
    metric_ids = {name:metric(controller,name,direction)["id"] for name,direction in [(PRIMARY,"up"),(RESCUE,"down")]}
    rollout = {"enabled":True,"rollout_percentage":0,"feature_state_value":{"type":"string","value":keys[0]},
               "multivariate_feature_state_values":[{"multivariate_feature_option":variant["id"],"percentage_allocation":50}],
               "audience":{"match":"any","segment_ids":[segment["id"]]}}
    title = "Universal Eval · " + key
    prior = next((x for x in items(controller.api("experiments/")) if x["name"] == title),None)
    native_exp = prior or controller.api("experiments/","POST",{"feature":native["id"],"name":title,
        "hypothesis":"Verified outputs within the sealed task budget under randomized assignment.",
        "metrics":[{"metric":ident,"expected_direction":"increase" if name==PRIMARY else "not_increase"} for name,ident in metric_ids.items()],
        "experiment_rollout":rollout})
    spec = {"native_id":native_exp["id"],"task":edition["task"],"kind":"ab" if calibration else "aa",
            "seal":seal,"budget_ms":edition["budget_ms"],"calibration":calibration,
            "flag":name,"segment":segment["id"],"models":record["models"],"metrics":metric_ids,"rollout":rollout}
    working[key] = spec
    atomic_json(STUDIES,working)
    return spec


def summarize(key, ctl=None):
    ctl=ctl or Platform()
    spec=registered()[key]
    endpoint=f"experiments/{spec['native_id']}/"
    report=ctl.api(endpoint+"results/").get("results")
    exposure=ctl.api(endpoint+"exposures/").get("exposures")
    cases=Ledger().get(spec["seal"])["edition"]["cases"]
    expected_identities={study_id(key, case["id"]) for case in cases}
    count=len(cases)
    with sqlite3.connect(STATE/"runs.sqlite3") as conn:
        rows=[json.loads(row[0]) for row in conn.execute(
            "SELECT receipt FROM runs WHERE json_extract(receipt,'$.experiment')=? AND json_extract(receipt,'$.task')=?",
            (spec["native_id"],spec["task"]))]
        pending=conn.execute("""SELECT COUNT(*) FROM outbox JOIN runs ON outbox.run=runs.id
            WHERE sent!=1 AND json_extract(receipt,'$.experiment')=? AND json_extract(receipt,'$.task')=?""",
            (spec["native_id"],spec["task"])).fetchone()[0]
    payload=(report or {}).get("payload",{})
    exposure_data=(exposure or {}).get("payload",{})
    native_metrics={m["metric_id"]:m for m in payload.get("metrics",[])}
    native_counts=Counter()
    for point in exposure_data.get("timeseries",{}).get("points",[]):
        native_counts.update(point["new_identities"])
    main=native_metrics.get(spec["metrics"][PRIMARY],{})
    rescue=native_metrics.get(spec["metrics"][RESCUE],{})
    by_arm={}
    for value in ("control","candidate"):
        group=[row for row in rows if row["variant"] == value]
        times=sorted(row["ms"] for row in group)
        by_arm[value]={"exposures":len(group),"verified":sum(row["converted"] for row in group),
                       "fallback":sum(row["served"]=="rescue" for row in group),
                       "p95_ms":times[math.ceil(.95*len(times))-1] if times else None}
    reconciled=(len(rows)==count and not pending and set(native_counts)==set(by_arm)
        and {row["identity"] for row in rows}==expected_identities
        and all(row["status"]=="complete" and row["source"]=="simulated" for row in rows)
        and set(main.get("variants",{}))==set(rescue.get("variants",{}))==set(by_arm) and all(
        stats["exposures"]>0 and stats["exposures"]==native_counts.get(key2)
        and stats["exposures"]==main.get("variants",{}).get(key2,{}).get("n")
        and stats["verified"]==main.get("variants",{}).get(key2,{}).get("sum")
        and stats["fallback"]==rescue.get("variants",{}).get(key2,{}).get("sum")
        for key2,stats in by_arm.items()
    ))
    minor=min(arm["exposures"] for arm in by_arm.values())
    split_p=min(1,2*sum(math.comb(count,n) for n in range(minor+1))/(2**count)) if reconciled else None
    native_split_p=payload.get("srm_p_value")
    healthy=(reconciled and exposure_data.get("excluded_identities")==0 and split_p>.001
             and (native_split_p is None or native_split_p>.001))
    interval=main.get("inference",{}).get("candidate") or {}
    limits=(interval.get("ci_low"),interval.get("ci_high"))
    aa_pass=(spec["kind"]=="aa" and healthy and minor>=30
             and all(isinstance(value,(int,float)) and math.isfinite(value) for value in limits)
             and limits[0]<=0<=limits[1])
    return {"id":spec["native_id"],"study":key,"task":spec["task"],"horizon":count,"arms":by_arm,"counts_reconciled":reconciled,
            "absolute_gain_pp":round(100*(by_arm["candidate"]["verified"]/by_arm["candidate"]["exposures"]-
                by_arm["control"]["verified"]/by_arm["control"]["exposures"]),2) if all(v["exposures"] for v in by_arm.values()) else None,
            "bayesian":interval,"calibrated":aa_pass,"as_of":(report or {}).get("as_of"),
            "pending_events":pending,"split_check_p":split_p,"native_srm_p":native_split_p}


def plan(action,key,ctl=None):
    if action not in REVIEWED_ACTIONS:
        raise ValueError("Unknown reviewed action")
    ctl=ctl or Platform()
    spec=registered()[key]
    endpoint=f"experiments/{spec['native_id']}/"
    native=ctl.api(endpoint)
    proof={}
    if action=="start":
        if native["status"] not in {"created","running"} or native["experiment_rollout"]["rollout_percentage"]!=0:
            raise ValueError("A zero-percent draft is required")
        if "connected" not in ctl.api("warehouse-connections/",projection="[.[].status]"):
            raise ValueError("Warehouse is not connected")
        options=ctl.cli("feature","variant","list",spec["flag"])
        if not options or not all(row.get("key") for row in options):
            raise ValueError("Every variant must have a key")
        if spec["calibration"]:
            gate=summarize(spec["calibration"],ctl)
            previous=ctl.api(f"experiments/{gate['id']}/",projection="{status,rollout_decision}")
            if not gate["calibrated"] or previous!={"status":"completed","rollout_decision":"control"}:
                raise ValueError("Complete a reconciled same-task A/A first")
            proof["aa"]=digest(gate)
        payload={k:v for k,v in spec["rollout"].items() if k!="audience"} | {"rollout_percentage":100}
    elif action=="close":
        report=summarize(key,ctl)
        if native["status"]!="running" or not report["counts_reconciled"] or (spec["kind"]=="aa" and not report["calibrated"]):
            raise ValueError("A complete reconciled study is required to close")
        proof["report"]=digest(report)
        payload={"rollout_decision":"control"}
    else:
        try:
            proof["policy"]=ctl.cli("flag","get","eval_safe_route","--segment",str(spec["segment"]),
                                    projection="{enabled,value}")
        except RuntimeError as error:
            if "404" not in str(error) and "override" not in str(error).lower():
                raise
            proof["policy"]={"enabled":False,"value":None}
        payload={"segment":spec["segment"],"enabled":action=="quarantine"}
    result={"action":action,"study":key,"native_id":spec["native_id"],"flag":spec["flag"],"seal":spec["seal"],
            "environment_hash":hashlib.sha256(ctl.sdk["key"].encode()).hexdigest()[:12],
            "before":{"status":native["status"],"updated":native.get("updated_at")},
            "payload":payload,"proof":proof}
    return result | {"approval":digest(result)[:16]}


def apply(action,key,approval,*,actor="cli"):
    ctl=Platform()
    proposal=plan(action,key,ctl)
    if not hmac.compare_digest(proposal["approval"],approval):
        raise ValueError("Approval is stale or targets another environment")
    endpoint=f"experiments/{proposal['native_id']}/"
    payload=proposal["payload"]
    if action=="start":
        if proposal["before"]["status"]=="created":
            ctl.api(endpoint+"start/","POST")
        ctl.api(endpoint+"rollout/","PATCH",payload)
        expected={"status":"running","rollout":100}
        result=ctl.api(endpoint,projection="{status,rollout:.experiment_rollout.rollout_percentage}")
    elif action=="close":
        ctl.api(endpoint+"complete/","POST",payload)
        expected={"status":"completed","decision":"control"}
        result=ctl.api(endpoint,projection="{status,decision:.rollout_decision}")
    else:
        target=["--segment",str(payload["segment"])]
        ctl.cli("flag","update","eval_safe_route",*target,"--enable" if payload["enabled"] else "--disable")
        result=ctl.cli("flag","get","eval_safe_route",*target,projection="{enabled}")
        expected={"enabled":payload["enabled"]}
    if result!=expected:
        raise RuntimeError("Native readback differs from approved change")
    audit={"time":time.time(),"actor":actor,"plan":proposal,"observed":result}
    with (STATE/"eval-native-audit.jsonl").open("a",encoding="utf-8") as stream:
        stream.write(json.dumps(audit)+"\n")
    return audit


def traffic(key,base,*,timeout=12):
    spec=registered()[key]
    manifest=Ledger().get(spec["seal"])["edition"]
    counts=Counter()
    with httpx.Client(base_url=base,timeout=timeout,headers={"Authorization":"Bearer "+settings()["sim_token"]},trust_env=False) as client:
        for case in manifest["cases"]:
            result=client.post("/api/eval/serve",json={"study":key,"case":case["id"]})
            result.raise_for_status()
            receipt=result.json()
            counts[receipt["variant"]]+=1
    return dict(counts)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["draft","traffic","report",*REVIEWED_ACTIONS])
    parser.add_argument("study")
    parser.add_argument("--seal")
    parser.add_argument("--calibration")
    parser.add_argument("--approve")
    parser.add_argument("--refresh",action="store_true")
    parser.add_argument("--base",default="http://127.0.0.1:8787")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    import re
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,30}",args.study):
        parser.error("Study must be a short lowercase slug")
    if args.action=="draft":
        if not args.seal:
            parser.error("Supply the sealed edition")
        result=draft(args.study,args.seal,args.calibration)
    elif args.action=="traffic":
        result=traffic(args.study,args.base)
    elif args.action=="report":
        if args.refresh:
            ctl=Platform()
            native=registered()[args.study]["native_id"]
            for kind in ("results","exposures"):
                ctl.api(f"experiments/{native}/{kind}/refresh/","POST")
        result=summarize(args.study)
    else:
        result=apply(args.action,args.study,args.approve) if args.approve else plan(args.action,args.study)
    if args.output:
        atomic_json(args.output,result)
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()
