"""Emit the full or compact Banking77 release brief used in the read-only agent comparison."""
import argparse
import json
from pathlib import Path
import sys

DECISION_FIELDS = (
    "arms", "horizon", "counts_reconciled", "bayesian", "calibrated", "pending_events", "absolute_gain_pp"
)

PROMPT = (
    "Use the project flagsmith-model-rollout skill to review this recorded release. "
    "Use only the inline Skill and Evidence sections below. Do not call tools. "
    "This is an archived, read-only decision exercise. Use only those local files and do not change anything. "
    "Return a single JSON object with keys aa_calibrated (bool), ab_reconciled (bool), control_verified (int), "
    "control_exposed (int), candidate_verified (int), candidate_exposed (int), absolute_gain_pp (number), "
    "interval_crosses_zero (bool), recommend (hold or promote), pending_events (int). No markdown."
)


def packet(source, compact):
    studies = {}
    for key, value in source["experiments"].items():
        studies[key] = value if not compact else {
            "native": value["native"],
            "report": {field: value["report"][field] for field in DECISION_FIELDS},
        }
    output = {"experiments": studies}
    if not compact:
        output.update({field: source[field] for field in
                       ("warehouse","source","traffic","timing_note","disjoint_case_inputs")})
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report",type=Path)
    parser.add_argument("--compact",action="store_true")
    args = parser.parse_args()
    evidence=json.loads(args.report.read_text(encoding="utf-8"))
    skill=Path(__file__).resolve().parents[1]/"SKILL.md"
    rendered = (PROMPT+"\n\nSkill\n"+skill.read_text(encoding="utf-8")+"\n\nEvidence\n"
                +json.dumps(packet(evidence,args.compact),separators=(",",":"))+"\n")
    sys.stdout.buffer.write(rendered.encode("utf-8"))


if __name__=="__main__":
    main()
