"""Live telemetry, Flagsmith projection parity, and one scope-bound approval tool."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlparse

import httpx

from harness.eval.incident import affected_cohort
from harness.eval.native import registered
from harness.runtime import settings
from .approved_incident import ApprovedIncident, TOOLS as APPROVAL_TOOLS
from .incident_agent import Workbench, inspect, installed_rollout_skill, recommend, run_mcp
from .platform import Platform
from .rollout import digest


READ_TOOLS = [
    {"name":name,"description":description,"annotations":{"readOnlyHint":True},
     "inputSchema":{"type":"object","additionalProperties":False}}
    for name,description in (
        ("inspect_live","Load the installed skill and inspect live verifier and native Flagsmith evidence."),
        ("propose_live","Preview the unique cohort quarantine indicated by live telemetry."),
    )
]
PROJECTION = "{id,status,allocation:.experiment_rollout.rollout_percentage,updated_at}"


def native_parity(ctl, ids):
    full = {}
    coverage = []
    for study, native_id in ids.items():
        endpoint = f"experiments/{native_id}/"
        raw = ctl.api(endpoint)
        compact = ctl.api(endpoint,projection=PROJECTION)
        expected = {field:raw[field] for field in ("id","status","updated_at")}
        expected["allocation"] = raw["experiment_rollout"]["rollout_percentage"]
        if compact!=expected:
            raise ValueError("Projected native output differs from the unprojected snapshot")
        full[study] = raw
        coverage.append({"study":study,"fields":compact,"facts_sha256":digest(expected),
                         "full_bytes":len(json.dumps(raw,separators=(",",":")).encode()),
                         "projected_bytes":len(json.dumps(compact,separators=(",",":")).encode())})
    return full,coverage


class LiveIncident(Workbench):
    tools = [*READ_TOOLS,*APPROVAL_TOOLS]

    def __init__(self, studies, relay, approval, trace, detail, *, skill_path=None):
        super().__init__(studies,trace)
        self.approval = approval
        self.relay = relay
        self.detail = detail
        self.skill_path = skill_path
        if urlparse(relay).hostname not in {"127.0.0.1","localhost","relay"}:
            raise ValueError("Use the disposable local relay")

    def snapshot(self):
        with httpx.Client(base_url=self.relay,timeout=10,trust_env=False,
                          headers={"Authorization":"Bearer "+settings()["sim_token"]}) as client:
            response = client.get("/api/eval/incident-telemetry",params=[("study",key) for key in self.studies])
            response.raise_for_status()
            return response.json()

    def record(self, name, result, **extra):
        if self.trace:
            with self.trace.open("a",encoding="utf-8") as stream:
                stream.write(json.dumps({"tool":name,"payload":result,**extra},separators=(",",":"))+"\n")

    def call(self, name, arguments):
        if name=="execute_approved":
            if set(arguments)!={"approval"}:
                raise ValueError("Supply only the approved digest")
            return self.execute(arguments["approval"],actor="human-approved-agent")
        if arguments!={}:
            raise ValueError("No arguments are required")
        ctl = Platform()
        if name=="inspect_live":
            skill = installed_rollout_skill(self.skill_path)
            registry = registered()
            snapshot = self.snapshot()
            live = inspect(self.studies,ctl,registry)
            native_ids = {item["study"]:item["native"]["id"] for item in live["studies"]}
            if native_ids!={key:row["native_id"] for key,row in snapshot["cohorts"].items()}:
                raise ValueError("Relay and native Flagsmith scope disagree")
            full, parity = native_parity(ctl,native_ids)
            candidate = affected_cohort(snapshot)
            self.readback = {"telemetry":snapshot,"live":live,"candidate":candidate,"cli_parity":parity}
            self.record(name,self.readback,skill_sha256=skill["sha256"])
            result = self.readback | {"installed_skill":skill}
            return result | {"unprojected_native":full} if self.detail=="full" else result
        if name!="propose_live" or self.readback is None:
            raise ValueError("Inspect live evidence before proposing")
        fresh = self.snapshot()
        target = affected_cohort(fresh)
        if fresh["boot"]!=self.readback["telemetry"]["boot"] or target!=self.readback["candidate"]:
            raise ValueError("Verifier telemetry changed. Inspect again.")
        if target is None:
            raise ValueError("No uniquely degraded cohort with a healthy control")
        result = recommend(self.readback["live"],"quarantine",target,ctl)
        self.record(name,result,telemetry_sha256=digest(fresh))
        return result

    def execute(self, digest, *, actor):
        if not self.approval.is_file():
            raise ValueError("Await the human's exact digest authorization")
        approved = ApprovedIncident(self.approval,self.studies,self.trace)
        snapshot = self.snapshot()
        if (snapshot["boot"]!=approved.authorization.get("boot")
                or affected_cohort(snapshot)!=approved.authorization["proposal"]["study"]):
            raise ValueError("Live telemetry no longer supports the approved scope")
        return approved.execute(digest,actor=actor)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study",action="append",required=True)
    parser.add_argument("--relay",required=True)
    parser.add_argument("--approval-file",type=Path,required=True)
    parser.add_argument("--trace",type=Path,required=True)
    parser.add_argument("--detail",choices=["full","compact"],default="compact")
    parser.add_argument("--operator-apply",metavar="APPROVED_DIGEST",
                        help="Apply via the operator CLI when the agent tool is unavailable")
    args = parser.parse_args()
    workbench = LiveIncident(args.study,args.relay,args.approval_file,args.trace,args.detail)
    if args.operator_apply is None:
        run_mcp(workbench)
    else:
        print(json.dumps(workbench.execute(args.operator_apply,actor="human-approved-operator")))


if __name__=="__main__":
    main()
