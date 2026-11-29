"""Bounded burst through the deployed HTTP entry point in an unused local lab."""
import argparse
import asyncio
from collections import Counter
import json
import os
from pathlib import Path
import time
import uuid
import httpx
from harness.tasks import STATE
from harness.runtime import settings
from .platform import Platform, atomic_json

async def check(base):
    ctl=Platform()
    spec=json.loads((STATE/"platform.json").read_text())["phases"]["aa"]
    if ctl.api(f"experiments/{spec['id']}/",projection=".status")!="created":
        raise RuntimeError("Use a draft calibration environment")
    token=settings()["sim_token"]
    async with httpx.AsyncClient(base_url=base,timeout=100,trust_env=False) as client:
        grid=(await client.get("/api/puzzle/0")).json()["grid"]
        body={"phase":"aa","grid":grid,"mode":"serve"}
        hdr={"Authorization":"Bearer "+token}
        requests=[dict(body,request_id=str(uuid.uuid4()),simulated_user=f"burst-{i}") for i in range(16)]
        start=time.perf_counter()
        responses=await asyncio.gather(*(client.post("/api/solve",headers=hdr,json=r) for r in requests))
        elapsed=time.perf_counter()-start
        counts=Counter(r.status_code for r in responses)
        if set(counts)!={200,429}:raise RuntimeError(f"Unexpected burst results: {counts}")
        winner=next(i for i,r in enumerate(responses) if r.status_code==200)
        r=responses[winner]
        replay=await client.post("/api/solve",headers=hdr,json=requests[winner])
        conflict=await client.post("/api/solve",headers=hdr,json=dict(requests[winner],grid="S       G"))
        unknown=await client.get("/api/runs")
        oversized=await client.post("/api/solve",content=b" "*18000)
        assert replay.json()==r.json() and conflict.status_code==409 and unknown.status_code==401 and oversized.status_code==413
        if any(response.json()["enrolled"] for response in responses if response.status_code==200):
            raise RuntimeError("Unexpected experimental exposure during load check")
        return {"simultaneous_requests":16,"http_counts":dict(counts),"seconds":round(elapsed,2),
                "retry_after":next(r.headers["retry-after"] for r in responses if r.status_code==429),
                "identical_replay":True,"conflicting_replay":conflict.status_code,
                "unauthenticated_history":unknown.status_code,"oversized":oversized.status_code,
                "enrolled":0,"served":dict(Counter(r.json()["served"] for r in responses if r.status_code==200))}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--unused-local-lab",action="store_true",required=True)
    p.add_argument("--base",default=os.getenv("RELAY_URL","http://127.0.0.1:8787"));p.add_argument("--output",type=Path)
    a=p.parse_args();result=asyncio.run(check(a.base))
    if a.output:atomic_json(a.output,result)
    print(json.dumps(result,indent=2))
