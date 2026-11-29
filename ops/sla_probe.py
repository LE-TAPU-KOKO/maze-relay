"""Save native boundary decisions and actual serving receipts for a released model."""
import argparse
import json
import uuid
from pathlib import Path
import httpx
from flagsmith import Flagsmith
from harness.runtime import settings
from harness.tasks import ROOT
from .platform import Platform,atomic_json

def probe(base):
    cfg=settings();management=Platform()
    native=management.cli("feature","get","solver_route",projection=".id")
    config=management.cli("api",f"api/__future__/environments/{management.sdk['key']}/features/{native}/")
    sdk=Flagsmith(environment_key=cfg["key"],api_url=cfg["url"]+"/api/v1/")
    rows=[]
    try:
        with httpx.Client(base_url=base,timeout=60,trust_env=False) as c:
            join=c.post("/api/join",json={});join.raise_for_status();who=join.json()["identity"]
            grid=c.get("/api/puzzle/1").json()["grid"]
            for budget,expected in [(20000,"wsp"),(1250,"hrm"),(1499,"hrm"),(1500,"wsp"),(20000,"wsp")]:
                flag=sdk.get_identity_flags(who,{"member":"yes","traffic":"clean","sla_ms":budget}).get_flag("solver_route")
                if flag.value!=expected:raise RuntimeError(f"Flagsmith {budget} ms resolved to {flag.value}")
                # The exact threshold is a read-only check. Full standard and strict profiles also run inference.
                row={"sla_ms":budget,"native_route":flag.value,"native_variant":flag.variant,"enrolled":bool(flag.experiment and flag.experiment.in_experiment)}
                if budget in (1250,20000):
                    result=c.post("/api/solve",json={"request_id":str(uuid.uuid4()),"grid":grid,"mode":"serve","sla_ms":budget})
                    result.raise_for_status();r=result.json()
                    if r["assigned"]!=expected or r["enrolled"]:raise RuntimeError("Serving disagrees with the native decision")
                    row.update({k:r.get(k) for k in ("id","identity","puzzle","boot","assigned","served","ms","reason","budget_ms")})
                rows.append(row)
    finally:sdk.close()
    return {"rule":"sla_ms LESS_THAN 1500","feature":"solver_route","native_configuration":config,"readbacks":rows}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--base",default="http://127.0.0.1:8787")
    p.add_argument("--output",type=Path,default=ROOT/"evidence/sla-routing.json")
    args=p.parse_args();result=probe(args.base);atomic_json(args.output,result)
    print(json.dumps(result,indent=2))
