"""Read-only operator tools. Mutations use the separately reviewed rollout command."""
import argparse
import json
import time
from pathlib import Path
from harness.tasks import STATE
from .platform import Platform,atomic_json

def inspect(phase):
    ctl=Platform()
    manifest=json.loads((STATE/"platform.json").read_text())
    exp=manifest["phases"][phase]
    start=time.perf_counter()
    observed=ctl.api(f"experiments/{exp['id']}/",projection="{id,status,rollout:.experiment_rollout.rollout_percentage,rollout_decision}")
    warehouse=ctl.api("warehouse-connections/",projection="[.[] | {status,warehouse_type}]")
    file=STATE/"public-report.json"
    report=json.loads(file.read_text()) if file.exists() else {}
    relevant=report.get("experiment")==exp["id"]
    if observed["status"]=="created":next_step="review_start"
    elif observed["status"]=="completed":next_step="verify_serving"
    elif not relevant or not report["counts_reconciled"]:next_step="collect_and_reconcile"
    elif report["recommendation"]=="promote":next_step="request_promotion_approval"
    elif report["recommendation"]=="calibrated":next_step="review_calibration_completion"
    else:next_step="hold"
    return {"feature":exp["flag"],"experiment":observed,"warehouse":warehouse,"next":next_step,
            "identities":report.get("identities") if relevant else None,"cli_reads":ctl.calls,
            "cli_stdout_bytes":ctl.bytes,"elapsed_ms":round(1000*(time.perf_counter()-start))}

def footprint(phase):
    import tiktoken
    codec=tiktoken.get_encoding("o200k_base")
    ctl=Platform()
    exp=json.loads((STATE/"platform.json").read_text())["phases"][phase]["id"]
    source=f"experiments/{exp}/results/"
    expr="{as_of:.results.as_of,metrics:[.results.payload.metrics[]|{id:.metric_id,variants:(.variants|map_values({n,sum})),inference:.inference}]}"
    def measure(projection):
        t=time.perf_counter()
        data=ctl.api(source,projection=projection)
        packed=json.dumps(data,separators=(",",":"),ensure_ascii=False)
        return data,{"bytes":len(packed.encode()),"tokens":len(codec.encode(packed)),
                     "elapsed_ms":round((time.perf_counter()-t)*1000)}
    raw,full=measure(None)
    compact,reduced=measure(expr)
    result=raw["results"]
    expected={"as_of":result["as_of"],"metrics":[{"id":m["metric_id"],"variants":{k:{"n":v["n"],"sum":v["sum"]} for k,v in m["variants"].items()},"inference":m["inference"]} for m in result["payload"]["metrics"]]}
    if compact!=expected:raise RuntimeError("The projection lost required evidence")
    return {"experiment":exp,"task":"Retrieve native arm counts, conversions and inference for each metric",
            "encoding":"o200k_base","scope":"serialized tool response only","unfiltered":full,
            "projected":reduced,"saved_percent":round(100*(1-reduced["tokens"]/full["tokens"]),1),
            "facts_equal":True,"projection":expr}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["inspect","footprint"])
    p.add_argument("--phase",choices=["aa","ab"],default="ab")
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    record=(inspect if args.action=="inspect" else footprint)(args.phase)
    if args.output:atomic_json(args.output,record)
    print(json.dumps(record,indent=2))
