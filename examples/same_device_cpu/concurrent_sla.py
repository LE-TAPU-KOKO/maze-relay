"""Measure mixed-SLA Maze serving in a disposable, unstarted CPU lab."""
import argparse
import asyncio
from collections import Counter
from math import ceil
from pathlib import Path
import json
import time
import uuid

import httpx

from harness.runtime import settings
from harness.studies import generated_maze
from harness.tasks import STATE, grid_id, neighbours, shortest
from ops.platform import Platform, atomic_json
from ops.rollout import digest


def manifest():
    profiles = [(sla,"shifted" if shifted else "clean") for sla in (1250,20000)
                for shifted in (False,True) for _ in range(2)]
    return [{"id":f"sla-{wave}-{slot}","wave":wave,"seed":859110+wave*8+slot,
             "sla_ms":sla,"traffic":shape,"long":slot%2==1}
            for wave in range(3) for slot,(sla,shape) in enumerate(profiles)]


def validate_path(board, route):
    optimum = shortest(board)
    return bool(route and len(route)==len(optimum) and route[0]==optimum[0] and route[-1]==optimum[-1]
                and len(set(route))==len(route) and all(0<=index<len(board) and board[index]!="#" for index in route)
                and all(b in neighbours(a,30) for a,b in zip(route,route[1:])))


def distribution(receipts):
    output = {}
    for lane in ("strict","standard"):
        rows = [row for row in receipts if row["lane"]==lane]
        ms = sorted(row["http_ms"] for row in rows)
        output[lane] = {"count":len(rows),"p95_ms":ms[ceil(.95*len(ms))-1],
                        "http":dict(Counter(str(row["http"]) for row in rows)),
                        "within_sla_and_valid":sum(row["within_sla"] and row["verified_path"] for row in rows),
                        "fallbacks":sum(row.get("served")=="rescue" for row in rows)}
    return output


def require_disposable(ctl, relay):
    if ctl.operator["url"]!="http://flagsmith:8000" or relay!="http://relay:8787":
        raise ValueError("Run inside a disposable CPU Compose project")
    specs = json.loads((STATE/"platform.json").read_text(encoding="utf-8"))["phases"]
    for phase in ("aa","ab"):
        if ctl.api(f"experiments/{specs[phase]['id']}/",projection=".status")!="created":
            raise ValueError("Both historical release lanes must be unstarted drafts in this lab")


async def evaluate(relay, directory, expected_protocol=None, *, candidate_policy=False):
    require_disposable(Platform(),relay)
    receipts = []
    rows = manifest()
    boards = {row["id"]:generated_maze(row["seed"],row["long"]) for row in rows}
    protocol = {"transport":"Three waves of eight concurrent clients. Wait for each wave before starting the next.",
                "attribution":"Simulated evaluate intent with experimental enrollment disabled",
                "cases":[row|{"board":grid_id(boards[row["id"]])} for row in rows]}
    if expected_protocol is not None and json.loads(expected_protocol.read_text(encoding="utf-8"))!=protocol:
        raise ValueError("The generated workload differs from the published preregistration")
    path = directory/"protocol.json"
    if path.exists():
        raise ValueError("Use a fresh evidence directory and lab before issuing traffic")
    atomic_json(path,protocol)
    print(f"SLA protocol {digest(protocol)} sealed before traffic",flush=True)
    headers = {"Authorization":"Bearer "+settings()["sim_token"]}
    async with httpx.AsyncClient(base_url=relay,timeout=50,headers=headers,trust_env=False) as client:
        health = await client.get("/api/health")
        health.raise_for_status()
        boot = health.json()["boot"]
        routing = {}
        for sla in (1250,20000):
            for shape in ("clean","shifted"):
                policy = await client.get("/api/operator/routing",params={"sla_ms":sla,"traffic":shape})
                policy.raise_for_status()
                routing[f"{sla}-{shape}"] = policy.json()
        if candidate_policy and (routing["1250-clean"]["route"]!="hrm" or routing["20000-clean"]["route"]!="wsp"):
            raise ValueError("Expected native HRM strict override and LoopedWSP standard routing")

        async def solve(row):
            board = boards[row["id"]]
            start = time.monotonic()
            response = await client.post("/api/solve",json={"grid":board,"request_id":str(uuid.uuid4()),
                       "simulated_user":row["id"],"phase":"ab","intent":"evaluate","sla_ms":row["sla_ms"],
                       "traffic":row["traffic"]})
            elapsed = round((time.monotonic()-start)*1000,2)
            result = {"id":row["id"],"lane":"strict" if row["sla_ms"]==1250 else "standard",
                      "traffic":row["traffic"],"http":response.status_code,"http_ms":elapsed,
                      "within_sla":elapsed<=row["sla_ms"],"verified_path":False}
            if response.status_code==200:
                body = response.json()
                if body["boot"]!=boot or body["enrolled"] or body["status"]!="complete":
                    raise ValueError("Unexpected experiment enrollment, restart, or incomplete response")
                result.update(verified_path=validate_path(board,body["path"]), assigned=body["assigned"],
                              served=body["served"],reason=body["reason"])
            else:
                result["retry_after"] = response.headers.get("Retry-After")
            return result

        for wave in range(3):
            receipts.extend(await asyncio.gather(*(solve(row) for row in rows if row["wave"]==wave)))
        health = await client.get("/api/health")
        health.raise_for_status()
        if health.json()["boot"]!=boot:
            raise ValueError("The relay restarted during the measurement")
    report = {"protocol_sha256":digest(protocol),"boot":boot,"enrolled":0,"routing":routing,
              "lanes":distribution(receipts),"receipts":receipts}
    atomic_json(directory/"concurrent-sla.json",report)
    print(json.dumps(report["lanes"],separators=(",",":")),flush=True)


def run(args):
    relay = "http://relay:8787"
    ctl = Platform()
    require_disposable(ctl,relay)
    if not args.candidate_policy:
        return asyncio.run(evaluate(relay,args.output,args.expected_protocol))
    initial = ctl.cli("flag","get","solver_route",projection="{enabled,value}")
    if initial!={"enabled":True,"value":"hrm"}:
        raise ValueError("Expected the default flag in a fresh disposable lab")
    try:
        ctl.cli("flag","update","solver_route","--value","wsp")
        asyncio.run(evaluate(relay,args.output,args.expected_protocol,candidate_policy=True))
    finally:
        ctl.cli("flag","update","solver_route","--value","hrm")
        final = ctl.cli("flag","get","solver_route",projection="{enabled,value}")
        if final!=initial:
            raise RuntimeError("The disposable lab route did not restore")
        if (args.output/"concurrent-sla.json").is_file():
            atomic_json(args.output/"restoration.json",{"before":initial,"restored":final})


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--expected-protocol",type=Path)
    parser.add_argument("--candidate-policy",action="store_true")
    args = parser.parse_args()
    run(args)
