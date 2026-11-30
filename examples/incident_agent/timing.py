"""Time a disposable Flagsmith UI containment drill using its actual serving outcomes."""
import argparse
import json
from pathlib import Path
from time import monotonic, sleep, time
from urllib.parse import urlparse

from examples.incident_agent.lab_probe import measure
from ops.incident_agent import inspect
from ops.platform import Platform, atomic_json


BRIEF = ("An incident on audit-edge requires temporary scoped containment. "
         "Quarantine audit-edge and keep audit-control serving.")
TARGETS = ("audit-edge","audit-control")


def verify_containment(before, protected, targets=TARGETS):
    if before["boot"]!=protected["boot"] or len(protected["requests"])!=2:
        raise ValueError("Two canaries must use the original relay boot")
    affected, control = protected["requests"]
    if (affected["study"]!=targets[0] or affected["http"]!=409 or affected["exposure"]
            or control["study"]!=targets[1] or control["http"]!=200 or not control["verified"]
            or not control["exposure"]):
        raise ValueError("Readback must show targeted fencing and verified unaffected traffic")


def observe_manual(relay, slot, timeout, targets=TARGETS):
    ctl = Platform()
    if any(urlparse(url).hostname not in {"127.0.0.1","localhost","flagsmith","relay"}
           for url in (ctl.operator["url"],relay)):
        raise ValueError("Use the disposable local lab")
    before = measure(relay,*targets)
    if any(row["quarantined"] for row in before["live"]["studies"]):
        raise ValueError("Both cohorts must start with the unchanged routing policy")
    started_at, start = time(), monotonic()
    print(f"Investigate the recent verifier outcomes for {targets[0]} and {targets[1]}.",flush=True)
    print(f"In Flagsmith, change only eval_safe_route for Eval cohort {targets[0]}.",flush=True)
    while monotonic()-start < timeout:
        states = inspect(targets,ctl)["studies"]
        if states[1]["quarantined"]:
            raise ValueError("Unaffected control cohort changed")
        if states[0]["quarantined"]:
            protected = measure(relay,*targets,slot=slot)
            verify_containment(before,protected,targets)
            return {"workflow":"manual-dashboard","elapsed_ms":round((monotonic()-start)*1000),
                    "started_at":started_at,"observed_at":time(),"before":before,"protected":protected}
        sleep(0.25)
    raise TimeoutError("The manual dashboard change did not arrive")


def compare(manual, proposed, applied, before, protected):
    agent_policy = before["live"]["studies"]
    manual_policy = manual["before"]["live"]["studies"]
    targets = tuple(row["study"] for row in agent_policy)
    verify_containment(before,protected,targets)
    verify_containment(manual["before"],manual["protected"],targets)
    if (before["boot"]!=manual["before"]["boot"] or agent_policy!=manual_policy
            or any(agent["fixture"]==direct["fixture"]
                   for agent,direct in zip(protected["requests"],manual["protected"]["requests"]))):
        raise ValueError("Trials require the same starting policy, boot and fresh canaries")
    proposal = proposed["receipts"][-1]["payload"]
    if applied["approval"]!=proposal["approval"] or applied["native"]["plan"]["approval"]!=proposal["approval"]:
        raise ValueError("The machine applied a different proposal")
    start = proposed["started_at"]
    approved_at = applied["human_approved_at"]
    if start+proposed["wall_ms"]/1000>approved_at or applied["verified_at"]<approved_at:
        raise ValueError("The human approval must follow the proposal and precede verification")
    if protected["observed_at"] < applied["verified_at"]:
        raise ValueError("Fresh serving readback must follow the approved write")
    return {"manual_ui_ms":manual["elapsed_ms"],
            "agent_to_serving_readback_ms":round((protected["observed_at"]-start)*1000),
            "agent_to_native_readback_ms":round((applied["verified_at"]-start)*1000),
            "agent_to_proposal_ms":proposed["wall_ms"],
            "proposal_to_approval_ms":round((approved_at-start)*1000)-proposed["wall_ms"],
            "approval_to_native_readback_ms":round((applied["verified_at"]-approved_at)*1000)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode",required=True)
    watcher = modes.add_parser("watch-ui")
    watcher.add_argument("--relay",default="http://relay:8787")
    watcher.add_argument("--slot",type=int,required=True)
    watcher.add_argument("--timeout",type=float,default=900)
    watcher.add_argument("--affected",default=TARGETS[0])
    watcher.add_argument("--control",default=TARGETS[1])
    watcher.add_argument("--output",type=Path,required=True)
    reporter = modes.add_parser("compare")
    for field in ("manual","proposed","applied","before","protected"):
        reporter.add_argument(f"--{field}",type=Path,required=True)
    args = parser.parse_args()
    if args.mode=="watch-ui":
        if args.output.exists():
            parser.error("Use a fresh output file per measured UI run")
        result = observe_manual(args.relay,args.slot,args.timeout,(args.affected,args.control))
        atomic_json(args.output,result)
    else:
        result = compare(*(json.loads(getattr(args,field).read_text(encoding="utf-8-sig"))
                           for field in ("manual","proposed","applied","before","protected")))
    print(json.dumps(result,separators=(",",":")))


if __name__=="__main__":
    main()
