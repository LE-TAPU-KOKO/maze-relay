"""Run a persisted installed-skill incident session across a human approval."""
import argparse
import json
from pathlib import Path

from examples.incident_agent.live_lab import TARGETS
from examples.incident_agent.run_codex import launch


BRIEF = ("Load the installed Flagsmith rollout skill and investigate the two permitted local studies. "
         "Call inspect_live once. If recent verifier receipts identify exactly one affected cohort and a healthy "
         "control, use propose_live once. Report both cohorts' counts, intended action, affected segment, "
         "and exact digest. Stop for human approval. Do not execute a change in this turn.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex",required=True)
    parser.add_argument("--model",default="gpt-5.6-sol")
    parser.add_argument("--relay",default="http://127.0.0.1:8937")
    parser.add_argument("--detail",choices=("full","compact"),default="compact")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--resume",action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    lab = args.output.resolve()
    work = lab/"workspace"
    work.mkdir(parents=True,exist_ok=True)
    approval = lab/"approved.json"
    argv = ["--relay",args.relay,"--approval-file",str(approval),"--detail",args.detail]
    for study in TARGETS:
        argv.extend(["--study",study])
    skill = root/"skills"/"flagsmith-model-rollout"
    if args.resume:
        first = json.loads((lab/"proposal"/"summary.json").read_text(encoding="utf-8"))
        approved = json.loads(approval.read_text(encoding="utf-8"))["approval"]
        leaf, session = "verified", first["thread"]
        brief = (f"The human approved exactly {approved}. Call execute_approved once. "
                 "Report native and SDK verification for both cohorts.")
        expected = {"execute_approved":1}
    else:
        leaf, session, brief = "proposal", None, BRIEF
        expected = {"inspect_live":1,"propose_live":1}
    output = lab/leaf
    result = launch(args.codex,args.model,"ops.live_incident",argv,brief,output,skill=skill,
                    lean_host=True,session_workspace=work,resume=session)
    if result["calls"]!=expected or len(result["receipts"])!=sum(expected.values()):
        raise RuntimeError("Host did not complete the expected live workflow")
    (output/"summary.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"thread":result["thread"],"usage":result["usage"],"calls":result["calls"],
                      "final":result["final"]}))


if __name__=="__main__":
    main()
