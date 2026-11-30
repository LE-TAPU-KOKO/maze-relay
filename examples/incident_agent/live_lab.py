"""Prepare isolated cohorts and exercise verification through the live relay."""
import argparse
import json
import os
from pathlib import Path
from urllib.parse import urlparse

import httpx

from examples.incident_agent.lab_probe import measure
from harness.eval.contracts import Edition
from harness.eval.native import registered
from harness.eval.registry import Registry
from harness.eval.storage import Ledger
from harness.runtime import settings
from ops.native_eval import apply, draft, plan
from ops.platform import Platform
from ops.live_incident import LiveIncident


TARGETS = ("audit-live-west","audit-live-east")


def prepare(relay):
    ctl = Platform()
    if (urlparse(ctl.operator["url"]).hostname not in {"127.0.0.1","flagsmith"}
            or urlparse(relay).hostname not in {"127.0.0.1","relay"}):
        raise ValueError("Run this fixture inside its disposable Compose project")
    registry = Registry()
    if set(registry.models)!={"dispatch-v1","dispatch-v2"}:
        raise ValueError("The fixture requires the dispatch-only model registry")
    store = Ledger()
    for index,study in enumerate(TARGETS):
        # The agent prompt only identifies the two eligible cohorts. The verifier
        # sees actual requests and independently determines their outcome.
        cases = [{"id":f"case-{slot:02}","input":("express:remote" if index==0 and slot<6
                  else "standard:domestic"),"expected":("manual" if index==0 and slot<6 else "batch")}
                 for slot in range(18)]
        edition = Edition(id=study,title=study,task="dispatch",budget_ms=3000,
                          verifier="dispatch-label-v1",source="Disposable dispatch integration rehearsal",
                          models=["dispatch-v1","dispatch-v2"],cases=cases)
        _, models = registry.select(edition)
        spec = draft(study,store.seal(edition,models))
        native = ctl.api(f"experiments/{spec['native_id']}/",
                         projection="{status,rollout:.experiment_rollout.rollout_percentage}")
        if native["status"] in {"created","running"} and native["rollout"]==0:
            preview = plan("start",study,ctl)
            apply("start",study,preview["approval"],actor="disposable-live-fixture")
        elif native["status"]!="running":
            raise ValueError("Expected a disposable running study")
    samples = [measure(relay,*TARGETS,slot=slot) for slot in range(6)]
    with httpx.Client(base_url=relay,timeout=12,trust_env=False,
                      headers={"Authorization":"Bearer "+settings()["sim_token"]}) as client:
        response = client.get("/api/eval/incident-telemetry",params=[("study",key) for key in TARGETS])
        response.raise_for_status()
    return {"boot":samples[0]["boot"],"requests":[r for sample in samples for r in sample["requests"]],
            "telemetry":response.json()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--canary",type=int)
    parser.add_argument("--relay",default="http://relay:8787")
    parser.add_argument("--verify-proposal",action="store_true")
    args = parser.parse_args()
    relay = args.relay
    result = prepare(relay) if args.canary is None else measure(relay,*TARGETS,slot=args.canary)
    if args.verify_proposal:
        if args.canary is not None or relay!="http://relay:8787":
            parser.error("Proposal smoke requires the disposable container fixture")
        skill = Path(__file__).resolve().parents[2]/"skills"/"flagsmith-model-rollout"/"SKILL.md"
        os.environ["RELAY_INSTALLED_SKILL"] = str(skill)
        absent = Path("/tmp/relay-no-human-approval.json")
        if absent.exists():
            raise ValueError("Expected an unused approval path")
        bench = LiveIncident(TARGETS,relay,absent,None,"compact")
        inspection = bench.call("inspect_live",{})
        proposal = bench.call("propose_live",{})
        try:
            bench.call("execute_approved",{"approval":proposal["approval"]})
        except ValueError as error:
            if str(error)!="Await the human's exact digest authorization":
                raise
        else:
            raise AssertionError("Missing human approval failed to stop the write")
        result["proposal_smoke"] = {"candidate":inspection["candidate"],"cli_parity":inspection["cli_parity"],
                                    "proposal":proposal,"approval_missing_refused":True}
    print(json.dumps(result,separators=(",",":")))


if __name__=="__main__":
    main()
