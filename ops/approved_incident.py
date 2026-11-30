"""Execute one digest-scoped local incident action with operator authorization."""
import argparse
import hmac
import json
from pathlib import Path
from time import time
from urllib.parse import urlparse

from .incident_agent import Workbench, inspect, recommend, run_mcp
from .native_eval import apply
from .platform import Platform, atomic_json


TOOLS = [{
    "name": "execute_approved",
    "description": "Apply the exact human-approved incident digest and read back native and SDK state.",
    "inputSchema": {
        "type": "object", "additionalProperties": False, "required": ["approval"],
        "properties": {"approval": {"type": "string", "pattern": "^[0-9a-f]{16}$"}},
    },
}]


def authorize(summary, approval, output):
    """The operator runs this command after reviewing the agent's proposal."""
    trace = summary["receipts"]
    operations = [row["tool"] for row in trace]
    if operations not in (["inspect_studies","preview_incident"],["inspect_live","propose_live"]):
        raise ValueError("An inspected agent proposal is required")
    proposal = trace[-1]["payload"]
    if (not hmac.compare_digest(proposal["approval"],approval)
            or proposal["action"] not in {"quarantine","restore"} or proposal["writes"]!=0):
        raise ValueError("Approval differs from the agent's proposed change")
    # A human approval is a new local artifact for this specific proposal.
    grant = {"proposal":proposal,"approval":approval,"approved_at":time()}
    if operations[0]=="inspect_live":
        inspection = trace[0]["payload"]
        if inspection["candidate"]!=proposal["study"]:
            raise ValueError("Live telemetry did not select the proposed scope")
        grant["boot"] = inspection["telemetry"]["boot"]
    with output.open("x",encoding="utf-8") as stream:
        json.dump(grant,stream)


class ApprovedIncident(Workbench):
    tools = TOOLS

    def __init__(self, approval_path, studies, trace=None):
        super().__init__(studies,trace)
        if len(studies)!=2 or len(set(studies))!=2 or any(not s.startswith("audit-") for s in studies):
            raise ValueError("Use two distinct disposable audit studies")
        self.authorization = json.loads(approval_path.read_text(encoding="utf-8"))
        self.attempt = approval_path.with_suffix(".attempt.json")

    def call(self, name, arguments):
        if name!="execute_approved" or set(arguments)!={"approval"}:
            raise ValueError("Supply only the approved digest")
        return self.execute(arguments["approval"],actor="human-approved-agent")

    def execute(self, approval, *, actor):
        reviewed = self.authorization["proposal"]
        if not isinstance(approval,str) or not hmac.compare_digest(self.authorization["approval"],approval):
            raise ValueError("Digest has no human authorization")
        ctl = Platform()
        if urlparse(ctl.operator["url"]).hostname not in {"127.0.0.1","localhost","flagsmith"}:
            raise ValueError("The rehearsal runs in a disposable local lab")
        before = inspect(self.studies,ctl)
        current = recommend(before,reviewed["action"],reviewed["study"],ctl)
        if current!=reviewed:
            raise ValueError("Live state differs from the human-reviewed proposal")
        # Claim the authorization before the network write. An uncertain write
        # must be inspected without retrying the old authorization.
        try:
            with self.attempt.open("x",encoding="utf-8") as stream:
                json.dump({"approval":approval,"attempted_at":time()},stream)
        except FileExistsError as error:
            raise ValueError("Approval already attempted. Inspect the live state.") from error
        applied = apply(reviewed["action"],reviewed["study"],approval,actor=actor)
        after = inspect(self.studies,ctl)
        for previous, observed in zip(before["studies"],after["studies"]):
            expected = reviewed["after"] if previous["study"]==reviewed["study"] else previous["quarantined"]
            if observed["study"]!=previous["study"] or observed["quarantined"] is not expected:
                raise RuntimeError("Live SDK readback differs from the approved scope")
        receipt = {"approval":approval,"human_approved_at":self.authorization["approved_at"],
                   "native":applied,"sdk":after,"verified_at":time()}
        if self.trace:
            atomic_json(self.trace.with_name("approved-receipt.json"),receipt)
            with self.trace.open("a",encoding="utf-8") as stream:
                stream.write(json.dumps({"tool":name,"approval":approval,"readback":applied["observed"]})+"\n")
        return {"approval":approval,"native":applied["observed"],
                "cohorts":{row["study"]:row["quarantined"] for row in after["studies"]}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode",required=True)
    authorizer = sub.add_parser("authorize")
    authorizer.add_argument("summary",type=Path)
    authorizer.add_argument("approval")
    authorizer.add_argument("output",type=Path)
    server = sub.add_parser("mcp")
    server.add_argument("--file",type=Path,required=True)
    server.add_argument("--study",action="append",required=True)
    parser.add_argument("--trace",type=Path)
    args = parser.parse_args()
    if args.mode=="authorize":
        authorize(json.loads(args.summary.read_text(encoding="utf-8")),args.approval,args.output)
    else:
        run_mcp(ApprovedIncident(args.file,args.study,args.trace))


if __name__=="__main__":
    main()
