"""A resumable fixed-horizon study. Traffic is simulated; outcomes come from HTTP inference."""
import argparse
import hashlib
import json
import os
import random
import time
import uuid
from pathlib import Path

import httpx
from harness.tasks import STATE, puzzles, grid_id
from harness.runtime import settings
from .platform import atomic_json

def schedule_for(phase,count,seed):
    split="train" if phase=="aa" else "test"
    rows=puzzles(split)
    if not 1 <= count <= len(rows):raise ValueError("Sample count must fit the selected split")
    indices=list(range(len(rows)))
    random.Random(seed).shuffle(indices)
    schedule=[{"identity":f"{phase}-{seed}-{i:04}", "row":j,"puzzle":grid_id(rows[j]["question"])}
              for i,j in enumerate(indices[:count])]
    return schedule


def simulate(phase,count,seed,base):
    split="train" if phase=="aa" else "test"
    rows=puzzles(split)
    schedule=schedule_for(phase,count,seed)
    client=httpx.Client(base_url=base,timeout=90,headers={"Authorization":"Bearer "+settings()["sim_token"]},trust_env=False)
    config={"phase":phase,"count":count,"seed":seed,"split":split,"deadline_s":client.get("/api/health").json()["deadline_s"],
            "schedule_sha256":hashlib.sha256(json.dumps(schedule,sort_keys=True).encode()).hexdigest()}
    target=STATE/f"study-{phase}.json"
    if target.exists() and json.loads(target.read_text())!=config:raise ValueError("A prior study has different frozen parameters")
    atomic_json(target,config)
    print(json.dumps(config),flush=True)
    for i,job in enumerate(schedule):
        payload={"request_id":str(uuid.uuid5(uuid.NAMESPACE_URL,"maze-release/"+job["identity"])),"grid":rows[job["row"]]["question"],
                 "phase":phase,"simulated_user":job["identity"],"mode":"serve"}
        for attempt in range(5):
            try:
                result=client.post("/api/solve",json=payload)
                if result.status_code not in {202,429,502,503,504}:break
            except httpx.TransportError:
                if attempt==4:raise
            time.sleep(attempt+1)
        result.raise_for_status()
        r=result.json()
        if not r["enrolled"] or r["status"]!="complete":raise RuntimeError(f"Stop at {i}, unexpected receipt: {r['reason']}, {r['status']}, {r['variant']}")
        if (i+1)%10==0 or i<2:print(f"{i+1}/{count} {r['variant']} {r['reason']} {r['ms']}ms",flush=True)
    client.close()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("phase",choices=["aa","ab"]);p.add_argument("--count",type=int);p.add_argument("--seed",type=int,default=20261129)
    p.add_argument("--base",default=os.getenv("RELAY_URL","http://127.0.0.1:8787"))
    args=p.parse_args();simulate(args.phase,args.count or (200 if args.phase=="aa" else 800),args.seed,args.base)
