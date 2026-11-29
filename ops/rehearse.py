"""Exercise safety controls on an explicitly selected, unused local draft environment."""
import argparse
import json
import os
import time
import uuid
from pathlib import Path
import httpx
from harness.tasks import STATE
from harness.runtime import settings
from .platform import Platform,atomic_json
from .rollout import plan,apply

def rehearse(base):
    ctl=Platform()
    spec=json.loads((STATE/"platform.json").read_text())
    for exp in spec["phases"].values():
        state=ctl.api(f"experiments/{exp['id']}/",projection="{status,pct:.experiment_rollout.rollout_percentage}")
        if state!={"status":"created","pct":0}:raise ValueError("Use an unused draft environment for the safety rehearsal")
    for action in ("quarantine","kill"):
        if plan(action,"ab")["before"].get("enabled"):raise ValueError("Initial safety controls are already active")
    mutations=[]
    requests=[]
    def change(action):
        reviewed=plan(action,"ab")
        applied=apply(action,"ab",reviewed["approval"])
        if applied["observed"].get("enabled")!=reviewed["after"]:raise RuntimeError("Control readback failed")
        mutations.append({"action":action,"enabled":applied["observed"]["enabled"]})
    key=settings()["sim_token"]
    with httpx.Client(base_url=base,timeout=100,trust_env=False) as client:
        grid=client.get("/api/puzzle/0").json()["grid"]
        def send(case,board,traffic="clean",expected=200,reason=None,phase="aa"):
            r=client.post("/api/solve",headers={"Authorization":"Bearer "+key},json={
                "grid":board,"traffic":traffic,"phase":phase,"simulated_user":"guardrail-"+traffic,"request_id":str(uuid.uuid4())})
            if r.status_code!=expected:raise RuntimeError(f"{case}: {r.status_code} {r.text[:200]}")
            body=r.json()
            if reason and body["reason"]!=reason:raise RuntimeError(f"{case}: {body['reason']}")
            if body.get("enrolled"):raise RuntimeError("Rehearsal accidentally enrolled a participant")
            requests.append({"case":case,"http":r.status_code,**{k:body[k] for k in ("boot","identity","puzzle","assigned","reason","served","traffic","ms","enrolled") if k in body}})
        # Move one wall off the original path to create a topological distribution shift.
        wall=next(i for i,c in enumerate(grid) if c=="#" and 32<i<len(grid)-32 and i%30 not in (0,29))
        noisy=grid[:wall]+" "+grid[wall+1:]
        send("clean sentinel",grid,reason="verified")
        try:
            apply("quarantine","ab","unreviewed")
        except ValueError:stale_refused=True
        else:raise RuntimeError("Stale approval accepted")
        try:
            change("quarantine")
            send("shifted identity contained",noisy,"shifted",reason="segment_override")
            send("clean identity unaffected",grid,reason="verified")
        finally:change("release")
        send("weighted detour","S9G\n   \n###",reason="weighted_terrain")
        send("larger grid","S"+" "*1022+"G",reason="unsupported_pair_size")
        send("corrupt symbols","S?     G ",expected=422)
        send("unreachable goal","S##\n###\n##G",expected=422)
        try:
            change("kill")
            send("global emergency stop",grid,reason="emergency_stop")
        finally:change("resume")
        send("serving restored",grid,reason="verified")
        initial=ctl.cli("flag","get","solver_route",projection="{enabled,value}")
        if initial!={"enabled":True,"value":"hrm"}:raise ValueError("Unexpected baseline in rehearsal")
        send("draft default before swap",grid,phase="ab")
        try:
            ctl.cli("flag","update","solver_route","--value","wsp")
            send("draft default after swap",grid,reason="verified",phase="ab")
        finally:
            ctl.cli("flag","update","solver_route","--value","hrm")
        send("draft default restored",grid,phase="ab")
        if [r["assigned"] for r in requests[-3:]]!=["hrm","wsp","hrm"]:
            raise RuntimeError("Serving did not follow the updated feature value")
    boots={r["boot"] for r in requests if "boot" in r}
    if len(boots)!=1:raise RuntimeError("Serving process changed during rehearsal")
    return {"scope":"isolated self-hosted Flagsmith, experiments drafted at zero","unused_approval_refused":stale_refused,
            "same_boot":True,"mutations":mutations,"requests":requests}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--unused-local-lab",required=True,action="store_true")
    p.add_argument("--base",default=os.getenv("RELAY_URL","http://127.0.0.1:8787"))
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    report=rehearse(args.base)
    if args.output:atomic_json(args.output,report)
    print(json.dumps(report,indent=2))
