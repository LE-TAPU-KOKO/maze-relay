"""Read-only host tools for reproducing a recorded portable CLI lifecycle."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from harness.tasks import ROOT
from .incident_agent import Workbench, installed_rollout_skill, run_mcp
from .rollout import digest

DEFAULT = ROOT/"evidence"/"portable-workflow-transcript.json"
ACTIONS = ("draft","activate","rollback","archive")
TOOLS = [
    {"name":"load_workflow_skill","description":"Read the installed Flagsmith model rollout skill in this host.",
     "annotations":{"readOnlyHint":True},"inputSchema":{"type":"object","additionalProperties":False}},
    {"name":"review_workflow","description":"Read recorded native CLI plans, refused approvals and applied outcomes.",
     "annotations":{"readOnlyHint":True},"inputSchema":{"type":"object","additionalProperties":False}},
]
FUSED_TOOL = {
    "name":"audit_workflow","description":"Load the installed rollout skill and inspect verified lifecycle facts.",
    "annotations":{"readOnlyHint":True},"inputSchema":{"type":"object","additionalProperties":False},
}


def project(document):
    proof, records = document["proof"], document["transcript"]
    if sha256(json.dumps(records,sort_keys=True).encode()).hexdigest()!=proof["serialized_workflow_sha256"]:
        raise ValueError("Recorded portable response digest differs")
    if len(records)!=3*len(ACTIONS):
        raise ValueError("One review, refusal and applied receipt are required per stage")
    stages = {}
    refused = True
    for index,action in enumerate(ACTIONS):
        plan, stale, receipt = records[3*index:3*index+3]
        if (plan["action"]!=action or receipt["action"]!=action or plan["approval"]!=receipt["review"]
                or plan["after"]!=receipt["observed"]):
            raise ValueError("A portable transition is incomplete")
        stages[action] = receipt["observed"]
        refused &= stale=={"allow":False,"writes":0}
    return {"stages":stages,"stale_approval_refused_for_all":refused,
            "git_dependency_blocked_archive":proof["source_dependency_blocked_archive"],
            "sdk_observed_activation_and_rollback":proof["sdk_active_then_disabled"]}


class SkillReview(Workbench):
    tools = TOOLS

    def __init__(self, document, trace, mode):
        super().__init__([],trace)
        self.document = document
        self.summary = project(document)
        self.mode = mode
        self.loaded = False
        if mode=="fused":
            self.tools = [FUSED_TOOL]

    def call(self, name, arguments):
        if arguments!={}:
            raise ValueError("No arguments are required")
        if name=="audit_workflow" and self.mode=="fused":
            data = installed_rollout_skill() | {"facts":self.summary}
            payload = {"mode":self.mode,"skill_sha256":data["sha256"],"facts_digest":digest(self.summary),
                       "response_bytes":len(json.dumps(data,separators=(",",":")).encode())}
        elif name=="load_workflow_skill" and self.mode!="fused":
            data = installed_rollout_skill()
            self.loaded = True
            payload = {"name":data["name"],"sha256":data["sha256"]}
        elif name=="review_workflow" and self.loaded:
            data = self.document if self.mode=="full" else self.summary
            payload = {"mode":self.mode,"facts_digest":digest(self.summary),
                       "response_bytes":len(json.dumps(data,separators=(",",":")).encode())}
        else:
            raise ValueError("Load the installed skill before reviewing the lifecycle")
        if self.trace:
            with self.trace.open("a",encoding="utf-8") as stream:
                stream.write(json.dumps({"tool":name,"payload":payload},separators=(",",":"))+"\n")
        return data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace",type=Path)
    parser.add_argument("--mode",choices=("full","compact","fused"),required=True)
    parser.add_argument("--transcript",type=Path,default=DEFAULT)
    args=parser.parse_args()
    document = json.loads(args.transcript.read_text(encoding="utf-8"))
    run_mcp(SkillReview(document,args.trace,args.mode))


if __name__=="__main__":
    main()
