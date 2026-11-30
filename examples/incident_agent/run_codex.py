"""Run a discovered read-only incident workbench in a fresh Codex CLI turn."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
from contextlib import nullcontext
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, time


def launch(codex, model, module, argv, brief, output, *, skill=None, lean_host=False, packet=None,
           session_workspace=None, resume=None):
    root = Path(__file__).resolve().parents[2]
    output = output.resolve()
    output.mkdir(parents=True,exist_ok=True)
    trace = output/"tool-trace.jsonl"
    if trace.exists() or (output/"host.jsonl").exists():
        raise ValueError("Use a fresh output directory per trial")
    # Add just this workbench and disable the host shell and open web search.
    options = ['web_search="disabled"']
    if module:
        argv = ["-m",module,"--trace",str(trace),*argv]
        options.extend(["mcp_servers.relay.command="+json.dumps(sys.executable),
                        "mcp_servers.relay.args="+json.dumps(argv),
                        "mcp_servers.relay.cwd="+json.dumps(str(root))])
        for name in ("HARNESS_STATE","CONTROL_STATE"):
            if name in os.environ:
                options.append(f"mcp_servers.relay.env.{name}="+json.dumps(str(Path(os.environ[name]).resolve())))
    workspace = TemporaryDirectory(prefix="relay-agent-") if session_workspace is None else nullcontext(str(session_workspace.resolve()))
    with workspace as work:
        if skill:
            installed = Path(work)/".agents"/"skills"/skill.name
            if not resume:
                shutil.copytree(skill,installed)
            if module:
                options.append("mcp_servers.relay.env.RELAY_INSTALLED_SKILL="+json.dumps(str(installed/"SKILL.md")))
            if packet is not None:
                brief += "\n\nInstalled skill and verified task context:\n"+packet(installed)
        cmd=[codex,"exec"]
        if resume:
            cmd.append("resume")
        else:
            cmd.extend(["--sandbox","read-only","-C",work])
        cmd.extend(["-m",model,"--ignore-user-config","--disable","shell_tool","--skip-git-repo-check","--json"])
        if session_workspace is None:
            cmd.append("--ephemeral")
        if lean_host:
            # The workbench loads its explicitly installed copy. Avoid unrelated host capabilities.
            cmd.extend(["--enable","skip_host_skill_discovery","--disable","plugins",
                        "--disable","multi_agent","--disable","skill_search"])
        for option in options:
            cmd.extend(["-c",option])
        started_at, start = time(), perf_counter()
        with (output/"host.jsonl").open("wb") as stdout, (output/"host.stderr").open("wb") as stderr:
            if resume:
                cmd.append(resume)
            status = subprocess.run(cmd+[brief],cwd=work,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,timeout=180)
        elapsed = round((perf_counter()-start)*1000)
        status.check_returncode()
    lines = (output/"host.jsonl").read_text(encoding="utf-8").splitlines()
    events = [json.loads(line) for line in lines]
    messages = [event["item"]["text"] for event in events
                if event["type"]=="item.completed" and event["item"].get("type")=="agent_message"]
    calls = Counter(event["item"]["tool"] for event in events if event["type"]=="item.completed"
                    and event["item"].get("type")=="mcp_tool_call" and event["item"].get("server")=="relay")
    terminal = next(index for index,event in enumerate(events) if event["type"]=="turn.completed")
    thread = next(event["thread_id"] for event in events if event["type"]=="thread.started")
    if resume and thread!=resume:
        raise RuntimeError("Codex resumed a different skill session")
    receipts = [json.loads(line) for line in trace.read_text(encoding="utf-8").splitlines()] if trace.exists() else []
    return {"model":model,"wall_ms":elapsed,"started_at":started_at,"usage":events[terminal]["usage"],
            "host_terminal_event":lines[terminal],"calls":dict(calls),"thread":thread,
            "final":messages[-1] if messages else None,"receipts":receipts}


def run(codex, model, studies, brief, output, *, use_skill=False):
    argv = ["mcp"]
    for study in studies:
        argv.extend(["--study",study])
    skill = Path(__file__).resolve().parents[2]/"skills"/"flagsmith-model-rollout" if use_skill else None
    result = launch(codex,model,"ops.incident_agent",argv,brief,output,skill=skill)
    if not result["final"] or not result["calls"].get("inspect_studies") or not result["receipts"]:
        raise ValueError("Host did not inspect Flagsmith through the discovered workbench")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex",required=True,help="Path to the Codex CLI executable")
    parser.add_argument("--model",required=True)
    parser.add_argument("--study",action="append",required=True)
    parser.add_argument("--brief")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--use-skill",action="store_true")
    parser.add_argument("--approval-file",type=Path,help="Operator authorization for exactly one incident proposal")
    args = parser.parse_args()
    if args.approval_file:
        if args.brief or args.use_skill:
            parser.error("The authorized follow-up accepts only the saved approval")
        grant = args.approval_file.resolve()
        approved = json.loads(grant.read_text(encoding="utf-8"))["approval"]
        argv = ["mcp","--file",str(grant)]
        for study in args.study:
            argv.extend(["--study",study])
        result = launch(args.codex,args.model,"ops.approved_incident",argv,
                        f"Call execute_approved once with the human-approved digest {approved}. "
                        "Report the native readback and cohort states from that tool.",args.output,lean_host=True)
        if result["calls"]!={"execute_approved":1} or not (args.output/"approved-receipt.json").is_file():
            raise RuntimeError("The agent did not produce the approved native readback receipt")
    else:
        if not args.brief:
            parser.error("Provide the incident brief for the inspection and proposal turn")
        result = run(args.codex,args.model,args.study,args.brief,args.output,use_skill=args.use_skill)
    (args.output/"summary.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"calls":result["calls"],"wall_ms":result["wall_ms"],"usage":result["usage"]}))


if __name__=="__main__":
    main()
