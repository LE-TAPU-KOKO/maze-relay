"""A resumable fixed-horizon study. Each exposure comes from one real HTTP inference."""
import argparse
import json
import os
import time
import uuid

import httpx

from harness.runtime import settings
from harness.studies import STUDIES, LEGACY, cases_for, schedule_for, schedule_digest
from harness.tasks import STATE
from .platform import atomic_json


def simulate(phase,count,seed,base):
    if phase=="paper-traffic":
        raise ValueError("Use ops.paced for real 15-minute arrival windows")
    study=STUDIES[phase]
    if phase not in LEGACY and (count!=study.count or seed!=study.seed):
        raise ValueError("The registered research horizon and seed are fixed")
    cases=list(cases_for(phase,count,seed))
    schedule=[case for case,_ in cases]
    if len({case["puzzle"] for case in schedule})!=count:
        raise ValueError("The schedule contains duplicate inputs")
    headers={"Authorization":"Bearer "+settings()["sim_token"]}
    with httpx.Client(base_url=base,timeout=90,headers=headers,trust_env=False) as client:
        response=client.get("/api/health")
        response.raise_for_status()
        health=response.json()
        config={"phase":phase,"count":count,"seed":seed,"split":study.population,"deadline_s":health["deadline_s"],
                "schedule_sha256":schedule_digest(schedule)}
        if phase not in LEGACY:
            config["adapters"]={key:health["adapters"][key] for key in (study.control,study.candidate)}
            config["boot"]=health["boot"]
        target=STATE/f"study-{phase}.json"
        if target.exists() and json.loads(target.read_text())!=config:
            raise ValueError("A prior study has different frozen parameters")
        atomic_json(target,config)
        print(json.dumps(config),flush=True)
        for i,(case,board) in enumerate(cases):
            payload={"request_id":str(uuid.uuid5(uuid.NAMESPACE_URL,"maze-release/"+case["identity"])),
                     "grid":board,"phase":phase,"simulated_user":case["identity"],"mode":"serve"}
            if phase=="wall-shift":
                payload["traffic"]="shifted"
            result=send(client,payload)
            r=result.json()
            if not r["enrolled"] or r["status"]!="complete" or (
                phase not in LEGACY and r["boot"]!=config["boot"]
            ):
                raise RuntimeError(f"Stop at {i}, unexpected receipt: {r['reason']}, {r['status']}, {r['variant']}")
            if (i+1)%10==0 or i<2:
                print(f"{i+1}/{count} {r['variant']} {r['reason']} {r['ms']}ms",flush=True)


def send(client,payload):
    for attempt in range(5):
        try:
            result=client.post("/api/solve",json=payload)
            if result.status_code not in {202,429,502,503,504}:
                result.raise_for_status()
                return result
        except httpx.TransportError:
            if attempt==4:
                raise
        time.sleep(attempt+1)
    raise RuntimeError(f"Inference never reached a terminal response for {payload['request_id']}")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("phase",choices=sorted(STUDIES));p.add_argument("--count",type=int);p.add_argument("--seed",type=int)
    p.add_argument("--base",default=os.getenv("RELAY_URL","http://127.0.0.1:8787"))
    args=p.parse_args()
    study=STUDIES[args.phase]
    simulate(args.phase,args.count or study.count,args.seed if args.seed is not None else study.seed,args.base)
