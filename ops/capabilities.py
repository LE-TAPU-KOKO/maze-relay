"""Discover pinned rollout capabilities with a compact, bounded readback."""
import argparse
import json
from pathlib import PurePosixPath
import re
import sys

from harness.tasks import ROOT

STAGES = ("discover", "evaluate", "ship", "observe", "maintain")
INDEX = ROOT / "configs/agent-capabilities.json"
LOCAL = {
    "relay/flagsmith-rollout": ("skill", "skills/flagsmith-model-rollout/SKILL.md", "ship observe maintain",
                              "Run the complete CLI v2 feature flag lifecycle"),
    "relay/kaggle-evaluation": ("skill", "skills/maze-relay-kaggle/SKILL.md", "evaluate",
                               "Prepare Kaggle notebook baselines and verify a head-to-head or benchmark"),
    "relay/kaggle-bridge": ("integration", "ops/kaggle_bridge.py", "evaluate",
                           "Export Kaggle notebooks and ingest verified paired receipts"),
    "relay/task-verifier": ("integration", "harness/eval/tasks.py", "evaluate",
                           "Score predictions independently against the sealed task"),
    "relay/runtime-policy": ("integration", "harness/eval/external.py", "evaluate ship",
                             "Read the Flagsmith Kaggle admission gate with a passive SDK"),
    "relay/approval-freshness": ("hook", "ops/job.py", "ship",
                                "Revalidate review digest before a native management write"),
    "relay/rollout-readback": ("hook", "ops/job.py", "observe",
                              "Verify the experiment status and diagnosis after a change"),
    "relay/handoff": ("hook", "ops/job.py", "maintain",
                      "Save a compact release receipt for the next worker"),
    "relay/evidence-budget": ("hook", "ops/capabilities.py", "discover observe",
                              "Gate the byte budget before adding a tool result to context"),
    "relay/portable-runner": ("integration", "integrations/kaggle/runner.py", "evaluate",
                              "Execute the sealed Kaggle case matrix without service credentials"),
    "relay/reconcile-events": ("integration", "ops/native_eval.py", "observe",
                               "Reconcile native metrics with independent verified serving events"),
}


def catalog():
    entries = {}
    for key, (kind, path, stages, description) in LOCAL.items():
        if not (ROOT / path).is_file():
            raise ValueError(f"Missing shipped capability: {key}")
        entries[key] = {"id": key, "kind": kind, "path": path, "stages": stages.split(),
                        "description": description, "activation": "explicit"}
    for source_id, source in json.loads(INDEX.read_text(encoding="utf-8")).items():
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", source["repo"]) or not re.fullmatch("[0-9a-f]{40}", source["commit"]):
            raise ValueError(f"Invalid pinned source: {source_id}")
        for name, path, stages in source["skills"]:
            key = source_id + "/" + name
            filename = PurePosixPath(path)
            if (key in entries or not re.fullmatch(r"[a-zA-Z0-9._-]+/[a-zA-Z0-9._-]+", key)
                    or filename.name != "SKILL.md" or filename.is_absolute() or ".." in filename.parts
                    or not stages or not set(stages) <= set(STAGES)):
                raise ValueError(f"Malformed or repeated capability: {key}")
            entries[key] = {"id": key, "kind": "skill", "stages": stages, "activation": "optional",
                            "repository": source["repo"], "commit": source["commit"], "path": path}
    return entries


def search(entries, query, stage, limit):
    terms = re.findall(r"[a-z0-9]+", query.lower())
    if not terms and not stage:
        raise ValueError("Specify a search phrase or stage")
    hits = []
    for entry in entries.values():
        if stage and stage not in entry["stages"]:
            continue
        words = re.findall(r"[a-z0-9]+", (entry["id"] + " " + entry.get("description", "")).lower())
        if not set(terms) <= set(words):
            continue
        priority = sum(word in entry["id"] for word in terms)
        hits.append((entry["activation"] != "explicit", -priority, entry["id"], entry))
    return [{"id": row["id"], "kind": row["kind"], "activation": row["activation"]}
            for _, _, _, row in sorted(hits)[:limit]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("check")
    find = sub.add_parser("find")
    find.add_argument("query", nargs="?", default="")
    find.add_argument("--stage", choices=STAGES)
    find.add_argument("--limit", type=int, choices=range(1, 11), default=5, metavar="1-10")
    show = sub.add_parser("show")
    show.add_argument("key")
    guard = sub.add_parser("guard-output")
    guard.add_argument("--bytes", type=int, default=4096, metavar="BYTES")
    args = parser.parse_args()
    if args.action == "guard-output":
        if not 1 <= args.bytes <= 65536:
            parser.error("The evidence budget must be between 1 and 65536 bytes")
        measured = len(sys.stdin.buffer.read(args.bytes + 1))
        allowed = measured <= args.bytes
        print(json.dumps({"allow": allowed, "limit_bytes": args.bytes,
                          **({"observed_bytes": measured} if allowed else {"reason": "project-the-tool-response"})},
                         separators=(",", ":")))
        raise SystemExit(0 if allowed else 2)
    try:
        entries = catalog()
        if args.action == "check":
            result = {"total": len(entries), "shipped": len(LOCAL), "optional_pinned": len(entries) - len(LOCAL),
                      "autoloaded": 0}
        elif args.action == "find":
            result = search(entries, args.query, args.stage, args.limit)
        else:
            result = entries[args.key].copy()
            if result["activation"] == "optional":
                result["source"] = f"https://github.com/{result['repository']}/blob/{result['commit']}/{result['path']}"
    except (ValueError, KeyError) as error:
        parser.error(str(error))
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    main()
