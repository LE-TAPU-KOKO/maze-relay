"""Replay a previously served control identity on the same grid and process."""
import argparse
import json
import uuid
import httpx
from harness.tasks import ROOT, STATE
from .platform import atomic_json

def probe(stage,base):
    session=STATE/"release-probe-session.json"
    with httpx.Client(base_url=base,timeout=90,trust_env=False) as cli:
        grid=cli.get("/api/puzzle/1").json()["grid"]
        if stage=="after":
            cli.cookies.update(json.loads(session.read_text()))
        for _ in range(20):
            if stage=="before":
                cli.cookies.clear()
                join=cli.post("/api/join",json={})
                join.raise_for_status()
            result=cli.post("/api/solve",json={"request_id":str(uuid.uuid4()),"grid":grid,"mode":"serve"})
            result.raise_for_status()
            data=result.json()
            if stage=="after" or data["assigned"]=="hrm":break
        else:raise RuntimeError("Could not find a control identity")
        if stage=="before":atomic_json(session,dict(cli.cookies))
        keep=["id","identity","puzzle","assigned","served","variant","boot","reason","ms","enrolled","created"]
        record={key:data[key] for key in keep}
        if stage=="after":
            previous=json.loads((ROOT/"evidence"/"before-promotion.json").read_text())
            for key in ["identity","puzzle","boot"]:
                if previous[key]!=record[key]:raise RuntimeError("Probe mismatch in "+key)
            if record["assigned"]!="wsp" or record["served"]!="wsp" or record["enrolled"]:
                raise RuntimeError("Post-release serving did not match the approved policy")
        atomic_json(ROOT/"evidence"/(stage+"-promotion.json"),record)
        print(json.dumps(record,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=["before","after"])
    p.add_argument("--base",default="http://127.0.0.1:8787")
    args=p.parse_args()
    probe(args.stage,args.base)
