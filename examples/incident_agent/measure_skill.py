"""Compare complete recorded lifecycle evidence through a discovered skill."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from ops.skill_review import DEFAULT, project
from run_codex import launch

PROMPT = (
    "Use the installed $flagsmith-model-rollout skill for a read-only audit of a recorded CLI job. "
    "Discover and call load_workflow_skill, then call review_workflow. "
    "Return JSON with exactly four keys: stages, stale_approval_refused_for_all, git_dependency_blocked_archive, "
    "sdk_observed_activation_and_rollback. In stages, return observed fields for draft, activate, rollback and archive. "
    "No writes. Do not infer unobserved details."
)


def measure(args):
    document = json.loads(DEFAULT.read_text(encoding="utf-8"))
    expected = project(document)
    skill = ROOT/"skills"/"flagsmith-model-rollout"
    conditions=[(index,mode) for index in range(args.pairs)
                for mode in (("full","compact") if index%2==0 else ("compact","full"))]

    def observed(entry):
        index, mode = entry
        directory = args.output / f"pair-{index+1}-{mode}"
        item=launch(args.codex,args.model,"ops.skill_review",["--mode",mode],PROMPT,directory,skill=skill)
        text=(item["final"] or "").strip()
        fenced=re.fullmatch(r"```(?:json)?\s*(.*?)\s*```",text,re.DOTALL)
        answer=json.loads(fenced[1] if fenced else text)
        if answer!=expected or set(item["calls"])!={"load_workflow_skill","review_workflow"}:
            raise ValueError("Both host tools and exact outcome parity are required")
        return {"pair":index+1,"mode":mode,"usage":item["usage"],"wall_ms":item["wall_ms"],
                "calls":item["calls"],"trace":item["receipts"],"answer":answer}

    with ThreadPoolExecutor(max_workers=args.parallel) as pool:
        trials=list(pool.map(observed,conditions))
    by_mode=defaultdict(list)
    for trial in trials:
        by_mode[trial["mode"]].append(trial["usage"]["input_tokens"])
    result={"source":"Codex CLI discovery and read-only replay of a native portable lifecycle",
            "model":args.model,"pairs":args.pairs,"trials":trials,"facts_equal":True,
            "median_input_tokens":{key:median(values) for key,values in by_mode.items()},
            "scope":"A copied skill is loaded through a discovered tool. Native writes occurred in the source lifecycle. Review turns never write."}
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
    measure(parser.parse_args())
