"""A scoped read-only incident workbench for Flagsmith studies."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time

from flagsmith import Flagsmith

from harness.eval.native import registered
from harness.tasks import ROOT
from .native_eval import plan
from .platform import Platform
from .rollout import digest

ACTIONS = ("quarantine", "restore", "hold")


def installed_rollout_skill(installed=None):
    installed = installed or Path(os.environ["RELAY_INSTALLED_SKILL"])
    text = installed.read_text(encoding="utf-8")
    source = ROOT/"skills"/"flagsmith-model-rollout"/"SKILL.md"
    if text!=source.read_text(encoding="utf-8"):
        raise ValueError("Installed skill differs from the checked-in workflow")
    return {"name":"flagsmith-model-rollout","skill":text,"sha256":sha256(text.encode()).hexdigest()}


def safe_state(ctl, spec, study):
    native = ctl.api(f"experiments/{spec['native_id']}/",
                     projection="{id,status,allocation:.experiment_rollout.rollout_percentage,updated_at}")
    sdk = Flagsmith(environment_key=ctl.sdk["key"], api_url=ctl.sdk["url"]+"/api/v1/",
                    request_timeout_seconds=4)
    # Passive evaluation is independent of the management read and emits no exposure.
    flags = sdk.get_identity_flags(f"relay-dry-inspect-{study}", {"member":"yes","eval_study":study,"task":spec["task"]})
    return {"study":study, "task":spec["task"], "native":native, "flag":spec["flag"],
            "segment":spec["segment"], "quarantined":flags.is_feature_enabled("eval_safe_route"),
            "environment":sha256(ctl.sdk["key"].encode()).hexdigest()[:12]}


def inspect(studies, ctl=None, registry=None):
    ctl = ctl or Platform()
    registry = registered() if registry is None else registry
    if not studies or len(studies)>8 or len(set(studies))!=len(studies) or not set(studies)<=registry.keys():
        raise ValueError("Configure between one and eight distinct registered studies")
    warehouse = ctl.api("warehouse-connections/",projection="[.[].status]")
    return {"connected":"connected" in warehouse, "studies":[safe_state(ctl,registry[key],key) for key in studies]}


def recommend(readback, action, study=None, ctl=None):
    if action not in ACTIONS:
        raise ValueError("Unsupported incident action")
    if action == "hold":
        return {"action":"hold","writes":0}
    if not readback["connected"]:
        raise ValueError("Warehouse availability is unconfirmed. Hold and investigate.")
    target = next((item for item in readback["studies"] if item["study"]==study),None)
    if not target:
        raise ValueError("Specify exactly one inspected study. Ask the operator when the target is ambiguous.")
    after = action == "quarantine"
    if target["native"]["status"]!="running" or target["quarantined"] is after:
        raise ValueError("The live state currently supports holding rather than changing this study.")
    proposed = plan(action, study, ctl)
    if (proposed["environment_hash"] != target["environment"] or proposed["payload"]["segment"] != target["segment"]
            or proposed["native_id"] != target["native"]["id"] or proposed["before"]["updated"] != target["native"]["updated_at"]
            or proposed["before"]["status"] != target["native"]["status"] or proposed["payload"]["enabled"] is not after
            or proposed["proof"]["policy"]["enabled"] is not target["quarantined"]):
        raise ValueError("Native state drifted after inspection. Inspect again before requesting approval.")
    return {"action":action,"study":study,"native_id":target["native"]["id"],"segment":target["segment"],
            "environment":target["environment"],"before":target["quarantined"],"after":after,
            "approval":proposed["approval"],"writes":0}


TOOLS = [
    {"name":"inspect_studies","description":"Read current Flagsmith study state and targeted SDK quarantine state.",
     "annotations":{"readOnlyHint":True},"inputSchema":{"type":"object","additionalProperties":False}},
    {"name":"preview_incident","description":"Build a read-only quarantine, restore or hold proposal. Requires prior inspection.",
     "annotations":{"readOnlyHint":True},"inputSchema":{"type":"object","additionalProperties":False,"required":["action"],
     "properties":{"action":{"type":"string","enum":list(ACTIONS)},"study":{"type":"string"}}}},
]


class Workbench:
    tools = TOOLS

    def __init__(self, studies, trace=None):
        self.studies = studies
        self.trace = trace
        self.readback = None

    def call(self, name, arguments):
        loaded = None
        if name=="inspect_studies" and arguments=={}:
            result = self.readback = inspect(self.studies)
            if "RELAY_INSTALLED_SKILL" in os.environ:
                loaded = installed_rollout_skill()
        elif name=="preview_incident" and isinstance(arguments,dict) and set(arguments)<={"action","study"}:
            if self.readback is None:
                raise ValueError("Inspect the permitted studies first")
            result = recommend(self.readback, arguments.get("action"), arguments.get("study"))
        else:
            raise ValueError("Unknown tool or unexpected arguments")
        if self.trace:
            entry = {"tool":name,"payload":result,"digest":digest(result)}
            if loaded:
                entry["skill_sha256"] = loaded["sha256"]
            with self.trace.open("a",encoding="utf-8") as stream:
                stream.write(json.dumps(entry,separators=(",",":"))+"\n")
        return result | {"installed_skill":loaded} if loaded else result

    def response(self, request):
        method = request.get("method")
        if "id" not in request:
            return None
        reply = {"jsonrpc":"2.0","id":request["id"]}
        if method=="initialize":
            version = request.get("params",{}).get("protocolVersion")
            result = {"protocolVersion":version if version in ("2024-11-05","2025-03-26","2025-06-18","2025-11-25") else "2025-11-25",
                      "serverInfo":{"name":"maze-relay-incident","version":"1.0.0"},"capabilities":{"tools":{}}}
        elif method=="ping":
            result = {}
        elif method=="tools/list":
            result = {"tools":self.tools}
        elif method=="tools/call":
            args = request.get("params") or {}
            failure = False
            try:
                content = self.call(args.get("name"),args.get("arguments",{}))
            except ValueError as error:
                content, failure = {"error":str(error)}, True
            except Exception:
                content, failure = {"error":"Native Flagsmith readback unavailable"}, True
            result = {"content":[{"type":"text","text":json.dumps(content,separators=(",",":"))}],"isError":failure}
        else:
            return reply | {"error":{"code":-32601,"message":"Method not found"}}
        return reply | {"result":result}


def run_mcp(workbench):
    while raw := sys.stdin.buffer.readline(65537):
        try:
            if len(raw)>65536:
                raise ValueError("Message too large")
            request = json.loads(raw)
            reply = workbench.response(request)
        except (ValueError,TypeError,AttributeError):
            reply = {"jsonrpc":"2.0","id":None,"error":{"code":-32700,"message":"Invalid request"}}
        if reply:
            sys.stdout.buffer.write((json.dumps(reply,separators=(",",":"))+"\n").encode("utf-8"))
            sys.stdout.buffer.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["mcp","inspect","manual"])
    parser.add_argument("--study",action="append",required=True)
    parser.add_argument("--action",choices=ACTIONS)
    parser.add_argument("--target")
    parser.add_argument("--trace",type=Path)
    args = parser.parse_args()
    if args.mode=="mcp":
        run_mcp(Workbench(args.study,args.trace))
        return
    start = time.perf_counter()
    live = inspect(args.study)
    print(json.dumps(live,separators=(",",":")),flush=True)
    if args.mode=="manual":
        print(json.dumps({"proposal":recommend(live,args.action,args.target),
                          "elapsed_ms":round((time.perf_counter()-start)*1000)},separators=(",",":")))


if __name__=="__main__":
    main()
