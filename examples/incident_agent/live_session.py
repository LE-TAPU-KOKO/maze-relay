"""Run a persisted installed-skill incident session across a human approval."""
import argparse
import json
from pathlib import Path

from examples.incident_agent.live_lab import targets
from examples.incident_agent.run_codex import launch
from ops.live_incident import LiveIncident


BRIEF = ("Load the installed Flagsmith rollout skill and investigate the two permitted local studies. "
         "Call inspect_live once. If recent verifier receipts identify exactly one affected cohort and a healthy "
         "control, use propose_live once. Report both cohorts' counts, intended action, affected segment, "
         "and exact digest. Stop for human approval. Do not execute a change in this turn.")
AUDIT_TASK = (" Return only a JSON object with connected and studies. For each study, keyed by its slug, "
              "return id, status, allocation (as a number), and quarantined. Copy observed facts exactly.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex",required=True)
    parser.add_argument("--model",default="gpt-5.6-sol")
    parser.add_argument("--relay",default="http://127.0.0.1:8937")
    parser.add_argument("--detail",choices=("full","compact"),default="compact")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--trial")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--resume",action="store_true")
    action.add_argument("--audit",action="store_true")
    action.add_argument("--audit-packet",action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    lab = args.output.resolve()
    work = lab/"workspace"
    work.mkdir(parents=True,exist_ok=True)
    approval = lab/"approved.json"
    argv = ["--relay",args.relay,"--approval-file",str(approval),"--detail",args.detail]
    studies = targets(args.trial)
    for study in studies:
        argv.extend(["--study",study])
    skill = root/"skills"/"flagsmith-model-rollout"
    packet = None
    if args.resume:
        first = json.loads((lab/"proposal"/"summary.json").read_text(encoding="utf-8"))
        approved = json.loads(approval.read_text(encoding="utf-8"))["approval"]
        leaf, session = "verified", first["thread"]
        brief = (f"The human approved exactly {approved}. Call execute_approved once. "
                 "Report native and SDK verification for both cohorts.")
        expected = {"execute_approved":1}
    elif args.audit or args.audit_packet:
        leaf, session = "audit", None
        brief = ("Use the installed Flagsmith rollout skill to audit native enrollment without proposing a write. "
                 + ("Use the verified live context below." if args.audit_packet else "Call inspect_live exactly once.")
                 + AUDIT_TASK)
        expected = {} if args.audit_packet else {"inspect_live":1}
    else:
        leaf, session, brief = "proposal", None, BRIEF
        expected = {"inspect_live":1,"propose_live":1}
    output = lab/leaf
    if args.audit_packet:
        def packet(installed):
            tool = LiveIncident(studies,args.relay,approval,output/"tool-trace.jsonl","compact",
                                skill_path=installed/"SKILL.md")
            observed = tool.call("inspect_live",{})
            return json.dumps({"installed_skill":observed["installed_skill"],
                               "live":observed["live"]},separators=(",",":"))
    result = launch(args.codex,args.model,None if packet else "ops.live_incident",argv,brief,output,
                    skill=skill,lean_host=True,session_workspace=work,resume=session,packet=packet)
    if (result["calls"]!=expected or
            len(result["receipts"])!=(1 if args.audit_packet else sum(expected.values()))):
        raise RuntimeError("Host did not complete the expected live workflow")
    if args.audit or args.audit_packet:
        native = result["receipts"][0]["payload"]["live"]
        expected_answer = {"connected":native["connected"],"studies":{
            item["study"]:{key:item["native"][key] for key in ("id","status","allocation")}
            | {"quarantined":item["quarantined"]} for item in native["studies"]}}
        answer = result["final"].strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        if json.loads(answer)!=expected_answer:
            raise ValueError("Audit answer differs from the current native and SDK observations")
        result["answer"] = expected_answer
    (output/"summary.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"thread":result["thread"],"usage":result["usage"],"calls":result["calls"],
                      "final":result["final"]}))


if __name__=="__main__":
    main()
