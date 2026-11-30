"""Verify a prompt-to-proposal rehearsal and publish its scoped evidence."""
import argparse
import json
from pathlib import Path
from statistics import median


def completed_drill(reviewed, before, drill):
    quarantine, restore = drill["quarantine"], drill["restore"]
    protection, resumed = drill["protected"], drill["resumed"]
    expected = {"quarantine":True,"restore":False}
    for receipt in (quarantine,restore):
        plan = receipt["plan"]
        if (plan["study"]!=reviewed["study"] or plan["native_id"]!=reviewed["native_id"]
                or plan["environment_hash"]!=reviewed["environment"] or plan["payload"]["segment"]!=reviewed["segment"]
                or receipt["observed"]!={"enabled":expected[plan["action"]]}):
            raise ValueError("Operator receipt differs from the reviewed scope")
    if (quarantine["plan"]["approval"]!=reviewed["approval"]
            or quarantine["plan"]["action"]!="quarantine" or restore["plan"]["action"]!="restore"
            or before["boot"]!=protection["boot"] or before["boot"]!=resumed["boot"]
            or protection["live"]["studies"][0]["quarantined"] is not True
            or any(item["quarantined"] for item in resumed["live"]["studies"])
            or protection["live"]["studies"][1]["quarantined"]):
        raise ValueError("Verified same-process quarantine and restoration required")
    blocked, unaffected = protection["requests"]
    recovered, continued = resumed["requests"]
    if (blocked["study"]!=reviewed["study"] or blocked["http"]!=409 or blocked["exposure"]
            or blocked["outcome"]!="Protected cohort is fenced before exposure"
            or recovered["study"]!=reviewed["study"] or unaffected["study"]!=continued["study"]
            or blocked["fixture"]==recovered["fixture"] or unaffected["fixture"]==continued["fixture"]
            or not all(item["http"]==200 and item["exposure"] and item["verified"]
                       for item in (unaffected,recovered,continued))):
        raise ValueError("Fresh serving receipts did not prove cohort isolation and recovery")
    return drill | {"status":"verified"}


def build(directory):
    def read(name):
        return json.loads((directory/name).read_text(encoding="utf-8-sig"))
    runs = {name:read(f"verified-{name}/summary.json") for name in ("edge","ambiguous","hold")}
    edge = runs["edge"]
    plan = edge["receipts"][-1]["payload"]
    if plan["action"]!="quarantine" or plan["study"]!="audit-edge" or not plan["after"] or plan["writes"]!=0:
        raise ValueError("Missing scoped incident proposal")
    if runs["ambiguous"]["calls"].get("preview_incident") or runs["hold"]["receipts"][-1]["payload"]["action"]!="hold":
        raise ValueError("Host did not preserve ambiguity and hold boundaries")
    refusals = read("refusals.json")
    if len(refusals)!=2 or any(row["allow"] or row["writes"] for row in refusals):
        raise ValueError("Stale and wrong-target approvals must be refused")
    manual = read("manual-trials.json")
    if len(manual)!=3 or any(not item["scope_equal"] or item["approval"]!=plan["approval"] for item in manual):
        raise ValueError("Manual reference did not reproduce the proposed action")
    result = {"source":"Codex CLI MCP discovery, self-hosted Flagsmith CLI v2 and passive SDK",
              "traffic":"disposable incident rehearsal using operator-supplied simulated error signal",
              "runs":runs,"refusals":refusals,"manual_reference":manual,
              "comparison":{"agent_elapsed_ms":edge["wall_ms"],"manual_cli_median_ms":median(item["elapsed_ms"] for item in manual),
                            "scope":"one end-to-end agent proposal versus three scripted executions of an informed operator's two commands",
                            "includes_human_time":False},
              "before":read("before.json"),"approval":{"status":"awaiting-operator"}}
    if (directory/"drill.json").is_file():
        result["approval"] = completed_drill(plan,result["before"],read("drill.json"))
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    data=build(args.directory)
    args.output.write_text(json.dumps(data,indent=2,ensure_ascii=True)+"\n",encoding="utf-8")
