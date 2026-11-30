"""Compact read-only operator evidence for a coding agent."""
import argparse
import asyncio
import hashlib
import json
import os
import time
from pathlib import Path

import httpx

from harness.runtime import settings
from harness.tasks import STATE
from harness.studies import STUDIES, LEGACY
from .platform import Platform, atomic_json

PROJECTION = "{as_of:.results.as_of,metrics:[.results.payload.metrics[]|{id:.metric_id,variants:(.variants|map_values({n,sum})),inference:.inference}]}"


def inspect(phase):
    ctl=Platform()
    manifest=json.loads((STATE/"platform.json").read_text())
    exp=manifest["phases"][phase]
    start=time.perf_counter()
    observed=ctl.api(f"experiments/{exp['id']}/",projection="{id,status,rollout:.experiment_rollout.rollout_percentage,rollout_decision}")
    warehouse=ctl.api("warehouse-connections/",projection="[.[] | {status,warehouse_type}]")
    file=STATE/f"research/{phase}.json" if phase not in LEGACY else STATE/"public-report.json"
    report=json.loads(file.read_text()) if file.exists() else {}
    relevant=report.get("experiment")==exp["id"]
    if not any(w["status"]=="connected" for w in warehouse):next_step="restore_warehouse"
    elif observed["status"]=="created":next_step="review_start"
    elif observed["status"]=="completed":next_step="read_archive" if phase not in LEGACY else "verify_serving"
    elif not relevant or not report["counts_reconciled"]:next_step="collect_and_reconcile"
    elif report["recommendation"]=="promote":next_step="request_promotion_approval"
    elif report["recommendation"]=="calibrated":next_step="review_calibration_completion"
    elif phase not in LEGACY:next_step="review_research_close"
    else:next_step="hold"
    return {"feature":exp["flag"],"experiment":observed,"warehouse":warehouse,"next":next_step,
            "environment_hash":hashlib.sha256(ctl.sdk["key"].encode()).hexdigest()[:12],
            "identities":report.get("identities") if relevant else None,"cli_reads":ctl.calls,
            "cli_stdout_bytes":ctl.bytes,"elapsed_ms":round(1000*(time.perf_counter()-start))}


def expected_facts(result):
    def compact_number(n):
        return int(n) if isinstance(n,float) and n.is_integer() else n
    metrics=[]
    for metric in result["payload"]["metrics"]:
        variants={key:{"n":v["n"],"sum":compact_number(v["sum"])} for key,v in metric["variants"].items()}
        metrics.append({"id":metric["metric_id"],"variants":variants,"inference":metric["inference"]})
    return {"as_of":result["as_of"],"metrics":metrics}


def footprint(phase, archive=None):
    import tiktoken
    codec=tiktoken.get_encoding("o200k_base")

    def measure(value, elapsed=None):
        packed=json.dumps(value,separators=(",",":"),ensure_ascii=False)
        record={"bytes":len(packed.encode()),"tokens":len(codec.encode(packed))}
        if elapsed is not None:
            record["elapsed_ms"]=round((time.perf_counter()-elapsed)*1000)
        return record

    if archive:
        result=json.loads(archive.read_text(encoding="utf-8-sig"))
        full=measure({"results":result})
        reduced=measure(expected_facts(result))
        exp=None
    else:
        ctl=Platform()
        exp=json.loads((STATE/"platform.json").read_text())["phases"][phase]["id"]
        source=f"experiments/{exp}/results/"
        start=time.perf_counter()
        raw=ctl.api(source)
        full=measure(raw,start)
        start=time.perf_counter()
        compact=ctl.api(source,projection=PROJECTION)
        reduced=measure(compact,start)
        if compact!=expected_facts(raw["results"]):
            raise RuntimeError("The projection lost required evidence")
    return {"experiment":exp,"task":"Retrieve native arm counts, conversions and inference for each metric",
            "encoding":"o200k_base","scope":"serialized tool response only",
            "source":"archived native payload" if archive else "live Flagsmith CLI v2",
            "unfiltered":full,"projected":reduced,"saved_percent":round(100*(1-reduced["tokens"]/full["tokens"]),1),
            "facts_equal":True,"projection":PROJECTION}


async def routing_probes(base, phase="ab"):
    profiles=(("standard","clean",20000),("strict","clean",1250),
              ("boundary","clean",1500),("shifted","shifted",20000))
    auth={"Authorization":"Bearer "+settings()["sim_token"]}
    async with httpx.AsyncClient(base_url=base,headers=auth,timeout=8,trust_env=False) as client:
        async def probe(name,traffic,sla):
            response=await client.get("/api/operator/routing",params={"traffic":traffic,"sla_ms":sla,"phase":phase})
            response.raise_for_status()
            return {"profile":name,**response.json()}
        return await asyncio.gather(*(probe(*profile) for profile in profiles))


def operator_telemetry(base):
    auth={"Authorization":"Bearer "+settings()["sim_token"]}
    with httpx.Client(base_url=base,headers=auth,timeout=8,trust_env=False) as client:
        result=client.get("/api/operator/telemetry")
        result.raise_for_status()
        return result.json()


def diagnose(phase, base):
    start=time.perf_counter()
    native=inspect(phase)
    probes=asyncio.run(routing_probes(base,phase))
    boot_ids={probe["boot"] for probe in probes}
    handled={"flagsmith_route","segment_override","emergency_stop"}
    late_or_unknown=[probe["profile"] for probe in probes if probe["reason"] not in handled]
    strict=next(probe for probe in probes if probe["profile"]=="strict")
    if native["feature"]=="solver_route" and native["experiment"]["status"]=="completed":
        strict_ok=strict["route"]=="hrm" or strict["reason"]=="emergency_stop"
    else:
        strict_ok=None
    if len(boot_ids)!=1 or late_or_unknown or strict_ok is False:
        next_step="investigate_policy"
    elif any(p["reason"]=="emergency_stop" for p in probes):
        next_step="review_global_stop"
    elif any(p["reason"]=="segment_override" for p in probes):
        next_step="review_segment_containment"
    else:
        next_step=native["next"]
    return {"feature":native["feature"],"environment_hash":native["environment_hash"],
            "experiment":native["experiment"],"warehouse":native["warehouse"],
            "probes":probes,"same_boot":len(boot_ids)==1,"strict_policy_ok":strict_ok,
            "next":next_step,"cli_reads":native["cli_reads"],"sdk_probes":len(probes),
            "elapsed_ms":round(1000*(time.perf_counter()-start)),"writes":0}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["catalog","inspect","footprint","diagnose","telemetry"])
    p.add_argument("--phase",choices=sorted(STUDIES),default="ab")
    p.add_argument("--base",default=os.getenv("RELAY_URL","http://127.0.0.1:8787"))
    p.add_argument("--archive",type=Path,help="Native results JSON from a preserved study")
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    if args.archive and args.action!="footprint":
        p.error("--archive applies to footprint")
    if args.action=="catalog":
        record={phase:{"flag":study.flag,"models":[study.control,study.candidate],
                       "count":study.count,"population":study.population} for phase,study in STUDIES.items()}
    elif args.action=="inspect":
        record=inspect(args.phase)
    elif args.action=="telemetry":
        record=operator_telemetry(args.base)
    elif args.action=="diagnose":
        record=diagnose(args.phase,args.base)
    else:
        record=footprint(args.phase,args.archive)
    if args.output:
        atomic_json(args.output,record)
    print(json.dumps(record,indent=2))
