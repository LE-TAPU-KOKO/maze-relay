"""Run a discovered read-only incident workbench in a fresh Codex CLI turn."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter


def launch(codex, model, module, argv, brief, output, *, skill=None):
    root = Path(__file__).resolve().parents[2]
    output = output.resolve()
    output.mkdir(parents=True,exist_ok=True)
    trace = output/"tool-trace.jsonl"
    if trace.exists() or (output/"host.jsonl").exists():
        raise ValueError("Use a fresh output directory per trial")
    argv = ["-m",module,"--trace",str(trace),*argv]
    # Add just this workbench and disable the host shell and open web search.
    # Scope and evidence come from the subprocess, not the prompt.
    options = ["mcp_servers.relay.command="+json.dumps(sys.executable),
               "mcp_servers.relay.args="+json.dumps(argv),
               "mcp_servers.relay.cwd="+json.dumps(str(root)),
               'web_search="disabled"']
    for name in ("HARNESS_STATE","CONTROL_STATE"):
        if name in os.environ:
            options.append(f"mcp_servers.relay.env.{name}="+json.dumps(str(Path(os.environ[name]).resolve())))
    with TemporaryDirectory(prefix="relay-agent-") as work:
        if skill:
            installed = Path(work)/".agents"/"skills"/skill.name
            shutil.copytree(skill,installed)
            options.append("mcp_servers.relay.env.RELAY_INSTALLED_SKILL="+json.dumps(str(installed/"SKILL.md")))
        cmd=[codex,"exec","-m",model,"--ephemeral","--ignore-user-config","--disable","shell_tool",
             "--sandbox","read-only","--skip-git-repo-check","--json","-C",work]
        for option in options:
            cmd.extend(["-c",option])
        start = perf_counter()
        with (output/"host.jsonl").open("wb") as stdout, (output/"host.stderr").open("wb") as stderr:
            status = subprocess.run(cmd+[brief],stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,timeout=180)
        elapsed = round((perf_counter()-start)*1000)
        status.check_returncode()
    events = [json.loads(line) for line in (output/"host.jsonl").read_text(encoding="utf-8").splitlines()]
    messages = [event["item"]["text"] for event in events
                if event["type"]=="item.completed" and event["item"].get("type")=="agent_message"]
    calls = Counter(event["item"]["tool"] for event in events if event["type"]=="item.completed"
                    and event["item"].get("type")=="mcp_tool_call" and event["item"].get("server")=="relay")
    usage = next(event["usage"] for event in events if event["type"]=="turn.completed")
    receipts = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines()] if trace.exists() else []
    return {"model":model,"wall_ms":elapsed,"usage":usage,"calls":dict(calls),
            "final":messages[-1] if messages else None,"receipts":receipts}


def run(codex, model, studies, brief, output):
    argv = ["mcp"]
    for study in studies:
        argv.extend(["--study",study])
    result = launch(codex,model,"ops.incident_agent",argv,brief,output)
    if not result["final"] or not result["calls"].get("inspect_studies") or not result["receipts"]:
        raise ValueError("Host did not inspect Flagsmith through the discovered workbench")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex",required=True,help="Path to the Codex CLI executable")
    parser.add_argument("--model",required=True)
    parser.add_argument("--study",action="append",required=True)
    parser.add_argument("--brief",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    result = run(args.codex,args.model,args.study,args.brief,args.output)
    (args.output/"summary.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"calls":result["calls"],"wall_ms":result["wall_ms"],"usage":result["usage"]}))


if __name__=="__main__":
    main()
