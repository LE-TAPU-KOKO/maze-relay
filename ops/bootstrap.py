"""Create a private admin and warehouse once on a fresh local Flagsmith."""
import json
import os
import secrets
import time
from pathlib import Path
import httpx
from harness.tasks import STATE
from .platform import atomic_json, seed, items

def bootstrap():
    origin=os.getenv("FLAGS_ORIGIN","http://flagsmith:8000")
    ctl=Path(os.getenv("CONTROL_STATE",STATE));ctl.mkdir(parents=True,exist_ok=True)
    old_umask=os.umask(0o077)
    try:
        with httpx.Client(base_url=origin,timeout=15,trust_env=False) as client:
            for attempt in range(90):
                try:
                    v=client.get("/version/");v.raise_for_status();info=v.json()
                    if "self_hosted_data" in info:break
                except (httpx.HTTPError,ValueError):pass
                time.sleep(2)
            else:raise RuntimeError("Flagsmith did not become ready")
            if not info.get("experimentation_enabled"):raise RuntimeError("Experimentation must be enabled")
            login=ctl/"login.json"
            if not login.exists():
                if info["self_hosted_data"].get("has_users"):raise RuntimeError("Existing instance needs explicit operator credentials")
                atomic_json(login,{"email":"operator@maze.localhost","password":secrets.token_urlsafe(32)})
            creds=json.loads(login.read_text())
            def req(method,path,body=None):
                resp=client.request(method,"/api/v1/"+path,json=body)
                if resp.is_error:raise RuntimeError(f"Onboarding {method} {path.split('/')[0]} returned {resp.status_code}")
                return resp.json() if resp.content else {}
            if info["self_hosted_data"].get("has_users"):
                account=req("POST","auth/login/",creds)
            else:
                account=req("POST","auth/users/",dict(creds,re_password=creds["password"],first_name="Local",last_name="Operator",superuser=True))
            client.headers["Authorization"]="Token "+account["key"]
            def ensure(path,name,fields):
                found=next((v for v in items(req("GET",path)) if v["name"]==name),None)
                return found or req("POST",path.split("?")[0],dict(name=name,**fields))
            org=ensure("organisations/","Local ML Rollouts",{})
            proj=ensure(f"projects/?organisation={org['id']}","Maze Rollout Lab",{"organisation":org["id"]})
            env=ensure(f"environments/?project={proj['id']}","Development",{"project":proj["id"]})
            key=env["api_key"];ware=f"environments/{key}/warehouse-connections/"
            if not items(req("GET",ware)):req("POST",ware,{"warehouse_type":"postgres","config":{"source":"flagsmith_database"}})
            settings_file=ctl/"operator.json"
            if not settings_file.exists():
                admin=req("POST",f"organisations/{org['id']}/master-api-keys/",{"name":"Local rollout operator","is_admin":True})
                atomic_json(settings_file,{"url":origin,"cli":"/usr/local/bin/flagsmith","management":admin["key"],"project":proj["id"]})
            atomic_json(STATE/"sdk.json",{"url":origin,"key":key})
        seed()
    finally:os.umask(old_umask)
    print("Local access, two keyed experiment drafts and PostgreSQL warehouse ready")

if __name__=="__main__":bootstrap()

