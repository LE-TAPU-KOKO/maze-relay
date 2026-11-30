"""Run reproducible paired model and boundary tests over the normal serving API."""
import argparse
import hashlib
import json
import os
import random
from pathlib import Path
import time
import uuid

import httpx

from harness.arena import DEFAULT_MODELS
from harness.benchmarks import edition_from_report
from harness.evaluation import paired_summary, perturb
from harness.runtime import settings
from harness.tasks import STATE, grid_id, puzzles, shortest
from .platform import atomic_json
from .traffic import schedule_for


def cases(seed, count):
    held_out = puzzles("test")
    path = STATE / "study-ab.json"
    study = json.loads(path.read_text()) if path.exists() else {"count":800,"seed":20261129}
    reserved = {item["row"] for item in schedule_for("ab",study["count"],study["seed"])}
    remaining = [i for i in range(len(held_out)) if i not in reserved]
    if not 1 <= count <= len(remaining):
        raise ValueError(f"Choose 1–{len(remaining)} unused test rows")
    for position,row in enumerate(random.Random(seed).sample(remaining,count)):
        grid=held_out[row]["question"]
        yield {"family":"held_out","row":row,"grid":grid}
        yield {"family":"wall_shift","row":row,"grid":perturb(grid,seed+position)}


def request(client, base_receipt, id, *, grid, mode, traffic="clean", budget=None, models=None):
    payload={"grid":grid,"request_id":str(id),"mode":mode,"intent":"evaluate",
             "simulated_user":base_receipt,"traffic":traffic}
    if budget is not None:
        payload["arena_budget_ms"]=budget
    if models is not None:
        payload["arena_models"]=models
    for attempt in range(4):
        try:
            result=client.post("/api/solve",json=payload)
            if result.status_code not in {202,429,502,503,504}:
                return result
        except httpx.TransportError:
            if attempt==3:
                raise
        time.sleep(attempt+1)
    raise RuntimeError(f"Request {id} could not reach a terminal response")


def verify_fallback(body, grid):
    if body.get("enrolled") or body.get("served")!="rescue":
        return False
    sent=body.get("path")
    reference=shortest(grid)
    if not sent or sent[0]!=reference[0] or sent[-1]!=reference[-1] or len(set(sent))!=len(sent):
        return False
    side=int(len(grid)**.5)
    if any(not 0<=i<len(grid) or grid[i]=="#" for i in sent):
        return False
    if any(abs(a%side-b%side)+abs(a//side-b//side)!=1 for a,b in zip(sent,sent[1:])):
        return False
    def cost(path):
        return sum(int(grid[i]) if grid[i].isdigit() else 1 for i in path[1:])
    return cost(sent)==cost(reference)


def safety_cases(client, run_id):
    weighted="S9G"+"   "+"###"
    large="S"+" "*1598+"G"
    controls=[
        ("weighted",weighted,200,"weighted_terrain"),
        ("larger_grid",large,200,"unsupported_pair_size"),
        ("malformed","S?      G",422,None),
        ("unreachable","S#######G",422,None),
    ]
    results=[]
    for name,grid,status,reason in controls:
        response=request(client,"eval-"+run_id.hex[:10]+"-"+name,uuid.uuid5(run_id,name),
                         grid=grid,mode="serve")
        body=response.json()
        actual=body.get("reason")
        valid=response.status_code==status
        if status==200:
            valid=valid and actual==reason and verify_fallback(body,grid)
        results.append({"case":name,"status":response.status_code,"reason":actual or body.get("detail"),"pass":valid})
    response=client.post("/api/solve",content=b" "*17000)
    results.append({"case":"oversized_payload","status":response.status_code,"pass":response.status_code==413})
    return results


def run(base, seed, count, budget_ms, run_id, models=DEFAULT_MODELS):
    manifest=list(cases(seed,count))
    evidence_dir=STATE/"evaluation"
    headers={"Authorization":"Bearer "+settings()["sim_token"]}
    with httpx.Client(base_url=base,headers=headers,timeout=110,trust_env=False) as client:
        health=client.get("/api/health")
        health.raise_for_status()
        service=health.json()
        if any(k not in service["adapters"] for k in models):
            raise RuntimeError("Paired evaluation needs both reference adapters")
        sealed={
            "run":str(run_id),"seed":seed,"samples_per_family":count,"budget_ms":budget_ms,
            "boot":service["boot"],"adapters":{k:service["adapters"][k] for k in models},
            "cases":[{**{k:v for k,v in item.items() if k!="grid"},"puzzle":grid_id(item["grid"])} for item in manifest],
        }
        fingerprint=hashlib.sha256(json.dumps(sealed,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        seal=evidence_dir/f"{run_id}-manifest.json"
        if seal.exists() and json.loads(seal.read_text())!=sealed:
            raise ValueError("Evaluation run ID already bound to a different manifest or boot")
        atomic_json(seal,sealed)
        warm=request(client,"eval-"+run_id.hex[:10]+"-warmup",uuid.uuid5(run_id,"warmup"),
                     grid=puzzles("train")[0]["question"],mode="arena",budget=90000,models=models)
        warm.raise_for_status()
        if warm.json().get("enrolled"):
            raise RuntimeError("An evaluation warmup unexpectedly entered an experiment")
        played=[]
        grouped={family:[] for family in ("held_out","wall_shift")}
        skipped=[]
        for number,item in enumerate(manifest):
            recv=request(client,f"eval-{run_id.hex[:10]}-{number}",uuid.uuid5(run_id,f"pair-{number}"),
                         grid=item["grid"],mode="arena",traffic="shifted" if item["family"]=="wall_shift" else "clean",
                         budget=budget_ms,models=models)
            case={**sealed["cases"][number],"request":str(uuid.uuid5(run_id,f"pair-{number}"))}
            if recv.status_code==409:
                skipped.append({**case,"reason":recv.json()["detail"]})
                continue
            recv.raise_for_status()
            receipt=recv.json()
            if receipt["enrolled"] or receipt["status"]!="complete" or receipt["boot"]!=service["boot"]:
                raise RuntimeError("Unexpected study membership, receipt state, or process change")
            record={**case,"winner":receipt["winner"],"winner_reason":receipt["winner_reason"],
                    "arena":[{k:v for k,v in result.items() if k!="path"} for result in receipt["arena"]]}
            played.append(record)
            grouped[item["family"]].append(record)
        safeguards=safety_cases(client,run_id)
        final=client.get("/api/health")
        final.raise_for_status()
        if final.json()["boot"]!=service["boot"]:
            raise RuntimeError("The serving process changed during the suite")
    return {"status":"complete","manifest_sha256":fingerprint,"run":sealed["run"],"seed":seed,
            "boot":service["boot"],"adapters":sealed["adapters"],"budget_ms":budget_ms,
            "enrolled":0,"scheduled_pairs":len(manifest),"paired":{k:paired_summary(v,models) for k,v in grouped.items()},
            "receipts":played,"skipped":skipped,"safety":safeguards,
            "pass":not skipped and all(check["pass"] for check in safeguards)}


def parse_budget(value):
    budget=int(value)
    if not 200<=budget<=90000:
        raise argparse.ArgumentTypeError("budget must be 200–90000 milliseconds")
    return budget


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",default=os.getenv("RELAY_URL","http://127.0.0.1:8787"))
    parser.add_argument("--count",type=int,default=6,help="Distinct rows and their paired wall-shift siblings")
    parser.add_argument("--seed",type=int,default=74019)
    parser.add_argument("--budget-ms",type=parse_budget,metavar="200..90000",default=20000)
    parser.add_argument("--run-id",type=uuid.UUID,default=None)
    parser.add_argument("--models",nargs=2,default=DEFAULT_MODELS,metavar=("CONTROL","CHALLENGER"))
    parser.add_argument("--output",type=Path)
    parser.add_argument("--title",default="Local paired benchmark")
    args=parser.parse_args()
    if args.models[0]==args.models[1]:
        parser.error("choose two different adapters")
    if not 1 <= len(args.title.strip()) <= 96:
        parser.error("title must be 1-96 characters")
    report=run(args.base,args.seed,args.count,args.budget_ms,args.run_id or uuid.uuid4(),tuple(args.models))
    atomic_json(STATE/"evaluation"/"latest.json",report)
    if args.output:
        atomic_json(args.output,report)
    print(json.dumps({k:v for k,v in report.items() if k not in {"receipts"}},indent=2))
    if not report["pass"]:
        raise SystemExit(1)
    seal=report["manifest_sha256"]
    edition=edition_from_report(seal,args.title.strip(),report)
    editions=STATE/"evaluation"/"editions"
    editions.mkdir(exist_ok=True)
    reports=STATE/"evaluation"/"reports"
    reports.mkdir(exist_ok=True)
    persisted=reports/(seal+".json")
    if not persisted.exists():
        atomic_json(persisted,report)
    target=editions/(seal+".json")
    if not target.exists():
        atomic_json(target,edition)
