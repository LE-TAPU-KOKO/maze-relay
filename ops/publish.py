"""Publish the judge-facing site from an explicit allowlist of public evidence."""
import argparse
import csv
import json
from pathlib import Path

from harness.benchmarks import edition_from_report
from harness.studies import STUDIES
from harness.tasks import ROOT, grid_id, puzzles, shortest, verify
from .platform import atomic_json

EVIDENCE = ROOT / "evidence"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def replay():
    fixture = read(ROOT / "film" / "request-paths.json")
    match = read(EVIDENCE / "media" / "arena-match.json")
    grid = puzzles("train")[1]["question"]
    if match["puzzle"] != grid_id(grid) or fixture["puzzle_hash"] != match["puzzle"]:
        raise ValueError("Public replay puzzle identity differs from the match")
    outcomes = []
    for arm in match["arena"]:
        route = fixture["path_indices"][fixture["paths_by_shot"]["arena"][arm["model"]]]
        marked = set(route[1:-1])
        prediction = "".join("o" if i in marked else value for i, value in enumerate(grid))
        if verify(grid, prediction, shortest(grid))[0] != route:
            raise ValueError("Public replay failed fixture verification")
        outcomes.append({key: arm[key] for key in ("model", "reason", "model_ms")} | {"path": route})
    return {"grid": grid, "puzzle": match["puzzle"], "winner": match["winner"], "arena": outcomes}


def benchmark(name, title, file):
    return edition_from_report(name, title, read(EVIDENCE / file), file)


def runs():
    names = ("before-promotion.json", "after-promotion.json")
    samples = []
    for name in names:
        receipt = read(EVIDENCE / name)
        record = {key: receipt[key] for key in ("assigned", "served", "variant", "reason", "ms", "puzzle")}
        record["profile"] = "Before promotion" if name.startswith("before") else "After promotion"
        record["mode"] = "serve"
        samples.append(record)
    for probe in read(EVIDENCE / "sla-routing.json")["readbacks"]:
        if "assigned" not in probe:
            continue
        record = {key: probe[key] for key in ("assigned", "served", "reason", "ms", "puzzle")}
        record.update(mode="serve", profile=f'{probe["sla_ms"]/1000:g} s SLA', variant=probe["native_variant"])
        samples.append(record)
    with (EVIDENCE / "ab-receipts.csv").open(encoding="utf-8", newline="") as stream:
        fallback = next(row for row in csv.DictReader(stream) if row["served"] == "rescue")
    samples.append({"assigned": fallback["assigned"], "served": fallback["served"],
                    "variant": fallback["variant"], "ms": float(fallback["request_ms"]),
                    "reason": fallback["reason"], "puzzle": fallback["puzzle_sha256_prefix"],
                    "mode": "serve", "profile": "Verified fallback"})
    return samples


def export():
    catalog = read(ROOT / "adapters.json")
    decisions_file = EVIDENCE / "research-decisions.json"
    decisions = read(decisions_file) if decisions_file.exists() else {}
    entries = []
    for phase, study in STUDIES.items():
        path = EVIDENCE / f"{phase}-summary.json"
        summary = read(path) if path.exists() else None
        if summary and not summary["counts_reconciled"]:
            raise ValueError(f"Refusing to publish a partially reconciled result for {phase}")
        decision = decisions.get(phase)
        if decision and (not summary or summary["experiment"] != decision["id"]):
            raise ValueError(f"The native decision differs from the experiment for {phase}")
        entries.append({"id": phase, "title": study.title, "flag": study.flag,
                        "seed": study.seed, "count": study.count, "population": study.population,
                        "control": study.control, "candidate": study.candidate,
                        "hypothesis": study.hypothesis, "result": summary, "decision": decision,
                        "status": "Released" if phase == "ab" else "Calibrated" if phase == "aa"
                                  else "Completed" if decision and decision["status"] == "completed"
                                  else "Reported" if summary else "Registered"})
    editions = [benchmark("reference-v1", "Reference robustness", "paired-evaluation.json")]
    if (EVIDENCE / "paired-iteration.json").exists():
        editions.append(benchmark("budget-v1", "Iteration budget challenge", "paired-iteration.json"))
    match = replay()
    return {"schema": 1, "models": {key: {k: model[k] for k in ("label", "family", "sha256")}
                                   for key, model in catalog.items()},
            "studies": entries, "replay": match, "runs": runs(), "editions": editions,
            "tokens": read(EVIDENCE / "cli-token-footprint.json")["projected"]["tokens"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT/"web"/"data"/"lab.json")
    target = parser.parse_args().output
    target.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(target, export())
    print(f"Published allowlisted lab data to {target}")
