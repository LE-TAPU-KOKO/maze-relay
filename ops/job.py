"""Compact decision hooks for a full Flagsmith CLI job."""
import argparse
import hmac
import json
import sys
from pathlib import Path

from harness.eval.external import KAGGLE_FLAG
from harness.studies import STUDIES
from harness.tasks import STATE
from .agent import diagnose, inspect
from .native_eval import REVIEWED_ACTIONS, plan as plan_native
from .platform import atomic_json
from .rollout import ACTIONS, digest, plan

ROUTES = {
    "discover": ("ops.agent catalog", "commands.md"),
    "design": ("ops.job route design", "lifecycle.md"),
    "inspect": ("ops.agent inspect", "commands.md"),
    "start": ("ops.rollout start", "lifecycle.md"),
    "research": ("ops.paced status", "research.md"),
    "notebook": ("ops.kaggle_bridge prepare", "kaggle.md"),
    "incident": ("ops.agent diagnose", "safety.md"),
    "decision": ("ops.agent inspect", "measurement.md"),
    "cleanup": ("ops.job verify", "lifecycle.md"),
    "publish": ("ops.publish", "lifecycle.md"),
}
EXTENSIONS = {
    "grill-me": {"repo": "mattpocock/skills", "when": "Unresolved scope or conflicting release criteria"},
    "ponytail": {"repo": "dietrichgebert/ponytail", "when": "Simplify an overbuilt change after safety checks are explicit"},
    "find-skills": {"repo": "vercel-labs/skills", "when": "Discover an implementation capability on demand"},
    "github": {"when": "Source review or publishing after explicit destination approval"},
    "browser": {"when": "Check the learner workflow or capture a specific production readback"},
}


def route(intent, phase):
    tool, reference = ROUTES[intent]
    study = STUDIES[phase]
    return {"stage": intent, "phase": None if intent == "notebook" else phase,
            "flag": KAGGLE_FLAG if intent == "notebook" else study.flag, "tool": tool,
            "reference": f"references/{reference}", "mode": "cli_first", "extensions": [],
            "next": "Read the chosen reference, then collect the smallest adequate evidence."}


def gate(action, phase, reviewed, *, study=None):
    if set(reviewed) != {"approval", "environment_hash"}:
        raise ValueError("Hook input requires approval and environment_hash only")
    if any(not isinstance(v,str) for v in reviewed.values()):
        raise ValueError("Hook inputs must be strings")
    fresh = plan_native(action,study) if study else plan(action,phase)
    allowed = hmac.compare_digest(reviewed["approval"],fresh["approval"]) and hmac.compare_digest(
        reviewed["environment_hash"],fresh["environment_hash"])
    scope={"study":study} if study else {"phase":phase}
    return {"allow": allowed, **scope, "target": fresh["flag"],
            "environment_hash": fresh["environment_hash"], "reason": "fresh_review" if allowed else "stale_review",
            "writes": 0}


def verify(phase, base=None):
    result = diagnose(phase,base) if base else inspect(phase)
    native = result["experiment"]
    return {"phase":phase,"id":native["id"],"status":native["status"],"decision":native["rollout_decision"],
            "next":result["next"],"same_boot":result.get("same_boot"),"writes":0}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="workflow",required=True)
    select=sub.add_parser("route");select.add_argument("intent",choices=ROUTES)
    select.add_argument("--phase",default="ab",choices=sorted(STUDIES))
    lookup=sub.add_parser("extensions");lookup.add_argument("capability",choices=EXTENSIONS)
    before=sub.add_parser("before-write");before.add_argument("action",choices=sorted(set(ACTIONS+REVIEWED_ACTIONS)))
    target=before.add_mutually_exclusive_group()
    target.add_argument("--phase",default="ab",choices=sorted(STUDIES))
    target.add_argument("--study")
    check=sub.add_parser("verify");check.add_argument("--phase",default="ab",choices=sorted(STUDIES))
    check.add_argument("--base")
    saved=sub.add_parser("handoff");saved.add_argument("--phase",default="ab",choices=sorted(STUDIES))
    args=parser.parse_args()
    if args.workflow=="route":
        result=route(args.intent,args.phase)
    elif args.workflow=="extensions":
        result={"capability":args.capability, **EXTENSIONS[args.capability], "autoload":False}
    elif args.workflow=="before-write":
        raw=sys.stdin.buffer.read(4097)
        if len(raw)>4096:
            parser.error("Hook input exceeds 4 KB")
        if args.action not in (REVIEWED_ACTIONS if args.study else ACTIONS):
            parser.error("Action unavailable for the selected scope")
        result=gate(args.action,args.phase,json.loads(raw),study=args.study)
    elif args.workflow=="handoff":
        observed=verify(args.phase)
        result={"observed":observed,"digest":digest(observed),"next":observed["next"]}
        directory=STATE/"agent"
        directory.mkdir(exist_ok=True)
        atomic_json(directory/(args.phase+"-resume.json"),result)
    else:
        result=verify(args.phase,args.base)
    print(json.dumps(result,separators=(",",":")))
    if result.get("allow") is False:
        raise SystemExit(2)


if __name__=="__main__":
    main()
