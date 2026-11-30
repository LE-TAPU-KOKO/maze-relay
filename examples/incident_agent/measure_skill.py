"""Compare complete recorded lifecycle evidence through a discovered skill."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from ops.skill_review import DEFAULT, project
from run_codex import launch

TASK = (
    "Return JSON with exactly four keys: stages, stale_approval_refused_for_all, git_dependency_blocked_archive, "
    "sdk_observed_activation_and_rollback. In stages, return observed fields for draft, activate, rollback and archive. "
    "No writes. Do not infer unobserved details."
)
CONDITIONS = {
    "full": ("Discover and call load_workflow_skill, then call review_workflow. ", {"load_workflow_skill":1,"review_workflow":1}),
    "compact": ("Discover and call load_workflow_skill, then call review_workflow. ", {"load_workflow_skill":1,"review_workflow":1}),
    "fused": ("Discover and call audit_workflow. ", {"audit_workflow":1}),
    "packet": ("Use only the installed skill and verified task context below. ", {}),
}


def measure(args):
    cli_version = subprocess.check_output([args.codex,"--version"],text=True).strip()
    document = json.loads(DEFAULT.read_text(encoding="utf-8"))
    expected = project(document)
    skill = ROOT/"skills"/"flagsmith-model-rollout"
    conditions=[(index,mode) for index in range(args.pairs)
                for mode in ((args.only,) if args.only else (("full","compact") if index%2==0 else ("compact","full")))]

    def observed(entry):
        index, mode = entry
        directory = args.output / f"pair-{index+1}-{mode}"
        instructions, calls = CONDITIONS[mode]
        prompt = ("Use the installed $flagsmith-model-rollout skill for a read-only audit of a recorded CLI job. "
                  + instructions + TASK)
        metadata = {}

        def packet(installed):
            skill_text = (installed/"SKILL.md").read_text(encoding="utf-8")
            payload = json.dumps({"skill":skill_text,"facts":expected},separators=(",",":"))
            metadata.update(skill_sha256=sha256(skill_text.encode()).hexdigest(),
                            sha256=sha256(payload.encode()).hexdigest(),response_bytes=len(payload.encode()))
            (directory/"packet.json").write_text(payload+"\n",encoding="utf-8")
            return payload

        item=launch(args.codex,args.model,None if mode=="packet" else "ops.skill_review",
                    ["--mode",mode],prompt,directory,skill=skill,lean_host=args.lean_host,
                    packet=packet if mode=="packet" else None)
        text=(item["final"] or "").strip()
        fenced=re.fullmatch(r"```(?:json)?\s*(.*?)\s*```",text,re.DOTALL)
        answer=json.loads(fenced[1] if fenced else text)
        if answer!=expected or item["calls"]!=calls:
            raise ValueError("The expected tool calls and exact outcome parity are required")
        return {"pair":index+1,"mode":mode,"usage":item["usage"],"wall_ms":item["wall_ms"],
                "host_terminal_event":item["host_terminal_event"],"calls":item["calls"],
                "trace":item["receipts"],"answer":answer,
                **({"packet":metadata} if metadata else {})}

    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        trials=list(pool.map(observed,conditions))
    by_mode=defaultdict(list)
    for trial in trials:
        by_mode[trial["mode"]].append(trial["usage"]["input_tokens"])
    result={"source":"Codex CLI discovery and read-only replay of a native portable lifecycle",
            "model":args.model,"cli_version":cli_version,"pairs":args.pairs,"trials":trials,
            "facts_equal":True,"lean_host":args.lean_host,
            "median_input_tokens":{key:median(values) for key,values in by_mode.items()},
            "scope":"An installed skill and verified lifecycle facts are loaded through a tool or a bounded startup packet. The review is read-only."}
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/"summary.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result["median_input_tokens"]))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex",required=True)
    parser.add_argument("--model",required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--pairs",type=int,choices=range(1,7),default=2)
    parser.add_argument("--parallel",type=int,choices=range(1,5),default=1)
    parser.add_argument("--only",choices=CONDITIONS,help="Measure only this host configuration")
    parser.add_argument("--lean-host",action="store_true",help="Only load capabilities required by this workflow")
    measure(parser.parse_args())
