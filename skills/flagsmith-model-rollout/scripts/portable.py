#!/usr/bin/env python3
"""Plan and verify a reversible Flagsmith CLI lifecycle outside Maze Relay."""
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlparse


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class CLI:
    def __init__(self):
        self.env = dict(os.environ, FLAGSMITH_NO_INPUT="true")
        try:
            self.key = self.env["FLAGSMITH_ENVIRONMENT"]
            self.project = self.env["FLAGSMITH_PROJECT"]
            self.origin = self.env["FLAGSMITH_API_URL"].rstrip("/")
        except KeyError as error:
            raise ValueError(f"Set {error.args[0]} explicitly") from None
        origin = urlparse(self.origin)
        if origin.scheme not in ("https","http") or not origin.hostname or origin.username or origin.password or origin.query:
            raise ValueError("Provide a standalone Flagsmith API origin")
        if not self.key or not self.project.isdecimal() or origin.fragment or origin.path:
            raise ValueError("Provide the project, environment key and Flagsmith API origin")
        self.calls = 0
        self.bytes = 0
        self.elapsed_ms = 0

    def call(self, *args, jq, environment=None):
        env = {**self.env, "FLAGSMITH_ENVIRONMENT": environment or self.key}
        start = time.monotonic()
        p = subprocess.run([self.env.get("FLAGSMITH_BINARY","flagsmith"), *args, "--json","--yes","--jq",jq],
                           env=env,capture_output=True,timeout=25)
        self.calls += 1
        self.elapsed_ms += round((time.monotonic() - start) * 1000)
        self.bytes += len(p.stdout)
        if p.returncode:
            raise ValueError(f"Flagsmith {args[0]} {args[1]} failed; review scoped CLI authentication and state")
        return json.loads(p.stdout or "null")

    def target(self):
        return {"project":self.project,"environment":digest(self.key)[:12],"origin":self.origin}


def feature(cli, key):
    items = cli.call("feature","list",jq=f"[.[]|select(.name=={json.dumps(key)})|.id]")
    if len(items) > 1:
        raise ValueError("Feature name is ambiguous in this project")
    return feature_details(cli,items[0]) if items else None


def feature_details(cli, feature_id):
    path = f"api/v1/projects/{cli.project}/features/{feature_id}/"
    return cli.call("api",path,"-X","GET",jq="{id,is_archived}")


def state(cli, key, environment=None):
    return cli.call("flag","get",key,jq="{enabled,value}",environment=environment)


def tracked_repo(root, key):
    def git(*args):
        return subprocess.run(["git","-C",str(root),*args],capture_output=True,text=True,timeout=10)
    if git("status","--porcelain","--untracked-files=no").stdout.strip():
        raise ValueError("Archive requires a clean tracked worktree")
    commit = git("rev-parse","--verify","HEAD")
    refs = git("grep","-Fl","-e",key,"HEAD","--")
    if commit.returncode or refs.returncode not in (0,1):
        raise ValueError("Git references could not be checked")
    if refs.stdout.strip():
        raise ValueError("Tracked source still references this feature")
    return commit.stdout.strip()


def archive_scope(cli, key, root, feature_id):
    project_head = tracked_repo(root,key)
    project_path = f"api/v1/projects/{cli.project}/"
    core = cli.call("api",project_path,"-X","GET",jq=".enable_dynamo_db") is False
    environments = cli.call("environment","list",jq="[.[]|{id,name,api_key}]")
    if not environments:
        raise ValueError("All project environments must be readable before archive")
    latest = []
    for environment in sorted(environments,key=lambda item:item["id"]):
        secret = environment["api_key"]
        snapshot = state(cli,key,secret)
        if snapshot.get("enabled") is not False:
            raise ValueError("A project environment still has this flag enabled")
        inventory = cli.call("api",project_path+f"features/?environment={environment['id']}&search={key}","-X","GET",
                             jq=f"{{next,rows:[.results[]|select(.id=={feature_id})|.num_identity_overrides]}}",
                             environment=secret)
        if inventory["next"] or len(inventory["rows"]) != 1:
            raise ValueError("Identity override inventory is incomplete")
        count = inventory["rows"][0]
        # The core API represents a feature with no identity overrides as null.
        if count != 0 and not (core and count is None):
            raise ValueError("Identity override inventory must prove zero before archive")
        flag = cli.call("api",f"api/__future__/environments/{secret}/features/{feature_id}/","-X","GET",
                        jq="{overrides:.segment_overrides}", environment=secret)
        if flag["overrides"] != []:
            raise ValueError("Remove segment overrides through a reviewed change before archiving")
        experiments = cli.call("api",f"api/v1/environments/{secret}/experiments/","-X","GET",
                               jq=f"{{next,active:[.results[] | select(.feature.id=={feature_id} and .status!=\"completed\") | .id]}}",
                               environment=secret)
        if experiments["next"] or experiments["active"]:
            raise ValueError("The project has unread or unfinished experiments for this feature")
        latest.append({"name":environment["name"],"hash":digest(secret)[:12],"identity_overrides":0})
    return {"git_head":project_head,"checked_environments":latest}


def plan(cli, action, key, *, value=None, root=None):
    item = feature(cli,key)
    if action == "draft":
        if item is not None:
            raise ValueError("The feature already exists. Read its state before choosing the next action.")
        evidence = {"before":None,"after":{"enabled":False,"value":value}}
    else:
        if item is None or item.get("is_archived"):
            raise ValueError("An unarchived feature is required")
        before = state(cli,key)
        if action == "archive":
            if not root:
                raise ValueError("Provide the consumer Git repository with --repo")
            evidence = {"feature_id":item["id"],"before":before,"after":{"archived":True},
                        "proof":archive_scope(cli,key,root,item["id"])}
        elif action == "activate":
            if before.get("enabled") is not False:
                raise ValueError("An inactive flag is required for activation")
            evidence = {"before":before,"after":{"enabled":True,"value":value}}
        else:
            if before.get("enabled") is not True:
                raise ValueError("An active flag is required to roll back")
            evidence = {"before":before,"after":{"enabled":False,"value":value}}
    body = {"scope":cli.target(),"feature":key,"action":action,**evidence}
    return {**body,"approval":digest(body)}


def apply(cli, proposal, approved):
    if not hmac.compare_digest(approved,proposal["approval"]):
        raise ValueError("Review digest is stale or belongs to a different scope")
    key, after, action = proposal["feature"], proposal["after"], proposal["action"]
    if action == "draft":
        cli.call("feature","create",key,"--value",after["value"],jq="{id,name}")
    elif action == "archive":
        cli.call("feature","update",key,"--archive",jq="{id}")
    else:
        option = "--enable" if after["enabled"] else "--disable"
        cli.call("flag","update",key,option,"--value",after["value"],jq="{enabled}")
    observed = {"archived":feature_details(cli,proposal["feature_id"])["is_archived"]} if action == "archive" else state(cli,key)
    if observed != after:
        raise ValueError("Native readback differs. Inspect before any retry.")
    return {"scope":proposal["scope"],"feature":key,"action":action,"review":approved,"observed":observed,
            "cli_calls":cli.calls,"cli_stdout_bytes":cli.bytes,"cli_elapsed_ms":cli.elapsed_ms}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["plan","gate","apply"])
    parser.add_argument("action",choices=["draft","activate","rollback","archive"])
    parser.add_argument("feature")
    parser.add_argument("--value")
    parser.add_argument("--repo",type=Path)
    parser.add_argument("--approve")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,47}",args.feature):
        parser.error("Use a valid Flagsmith feature name")
    if args.action!="archive" and (args.value is None or not 1 <= len(args.value) <= 120):
        parser.error("Supply a value between 1 and 120 characters")
    if args.mode!="plan" and not re.fullmatch("[a-f0-9]{64}",args.approve or ""):
        parser.error("Supply the exact approval digest from the reviewed plan")
    try:
        cli = CLI()
        preview = plan(cli,args.action,args.feature,value=args.value,root=args.repo)
        if args.mode == "plan":
            result = preview
        elif args.mode == "gate":
            result = {"allow":hmac.compare_digest(args.approve,preview["approval"]),"writes":0}
        else:
            result = apply(cli,preview,args.approve)
    except (KeyError, ValueError, OSError, subprocess.TimeoutExpired) as error:
        parser.exit(2,f"Portable rollout denied: {error}\n")
    print(json.dumps(result,separators=(",",":")))
    if result.get("allow") is False:
        raise SystemExit(2)


if __name__=="__main__":
    main()
