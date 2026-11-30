"""Prepare Kaggle notebooks and independently verify their evaluation receipts."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from typing import Literal

from pydantic import Field, JsonValue

from harness.eval.contracts import Digest, Edition, Immutable, Key, fingerprint
from harness.eval.external import KAGGLE_DEFAULT, KAGGLE_FLAG, kaggle_policy
from harness.eval.registry import Registry
from harness.eval.storage import Ledger
from harness.tasks import ROOT
from .platform import Platform, atomic_json, feature

ROOT_RUNNER = ROOT / "integrations/kaggle/runner.py"
KAGGLE_SLUG = re.compile(r"[a-zA-Z0-9_-]+/[a-z0-9]+(?:-[a-z0-9]+)*")
MAX_JSON = 48 * 1024 * 1024


class NotebookRow(Immutable):
    case: Key
    model: Key
    prediction: JsonValue
    duration_ms: float = Field(strict=True, ge=0, allow_inf_nan=False)
    error: Literal["adapter-error"] | None


class NotebookResult(Immutable):
    version: Literal[1]
    packet: Digest
    results: list[NotebookRow] = Field(min_length=2, max_length=24000)


def make_packet(registry, ledger, seal, mode, ids, policy):
    record = ledger.get(seal)
    if not record:
        raise ValueError("Unknown edition seal")
    edition = Edition.model_validate(record["edition"])
    if edition.visibility != "public":
        raise ValueError("A notebook may only receive public edition inputs")
    task, models = registry.select(edition)
    if record["models"] != {model.id: model.public() for model in models}:
        raise ValueError("The registered model revisions differ from the sealed edition")
    if mode not in ("benchmark", "head-to-head"):
        raise ValueError("Unknown notebook mode")
    if mode == "head-to-head" and len(models) != 2:
        raise ValueError("Head-to-head requires exactly two revisions in the sealed edition")
    cases = {case.id: case for case in edition.cases}
    if ids and (set(ids) - cases.keys() or len(ids) != len(set(ids))):
        raise ValueError("Case selection must be unique and inside the sealed edition")
    selected = tuple(cases[key] for key in (ids or cases))
    policy.check(mode, len(selected), len(models))
    packet = {"version": 1, "seal": seal, "mode": mode, "task": task.id, "verifier": task.revision,
              "budget_ms": edition.budget_ms, "policy_digest": fingerprint(policy.model_dump()),
              "runner_digest": sha256(ROOT_RUNNER.read_text(encoding="utf-8").encode()).hexdigest(),
              "models": {model.id: {"revision": model.revision, "digest": model.digest} for model in models},
              "cases": [{"id": case.id, "input": task.prepare(case.input, case.expected)[0]} for case in selected]}
    return {**packet, "packet": fingerprint(packet)}, edition, task, selected, models


def write_bundle(packet, directory, *, kernel=None, dataset=None):
    if bool(kernel) != bool(dataset) or any(not KAGGLE_SLUG.fullmatch(item) for item in (kernel, dataset) if item):
        raise ValueError("Supply both --kernel and --dataset as owner/slug for Kaggle CLI metadata")
    directory.mkdir(parents=True, exist_ok=True)
    slug = dataset.split("/")[1] if dataset else "maze-relay-evaluation"
    instruction = (
        "Set one callable per packet model ID in the final cell. For arbitrary models, mount the approved "
        "weights as Kaggle inputs and implement adapters here. Keep reference answers and service credentials local. "
        "Download only predictions.json for independent verification."
    )
    run = "\n".join([
        f"dataset_slug = {slug!r}",
        'candidates = [path for path in Path("/kaggle/input").rglob("packet.json") if path.parent.name == dataset_slug]',
        'local = Path("dataset/packet.json")',
        'if local.is_file(): candidates.append(local)',
        "packets = [json.loads(file.read_text(encoding='utf-8')) for file in candidates]",
        f"packet = next((item for item in packets if item.get('packet') == {packet['packet']!r}), None)",
        'if packet is None: raise ValueError(f"Mount the packet dataset {dataset_slug}.")',
        "adapters = {key: BASELINES[key] for key in packet['models'] if key in BASELINES}",
        "# Add one callable per remaining model ID here.",
        'output = Path("/kaggle/working")',
        'if not output.is_dir(): output = Path(".")',
        'print("Receipt rows:", run_packet(packet, adapters, output / "predictions.json"))',
    ])
    intro = "# Maze Relay evaluation\n\n" + instruction
    cells = [{"cell_type": "markdown", "metadata": {}, "source": intro}]
    cells += [{"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": body}
              for body in (ROOT_RUNNER.read_text(encoding="utf-8"), run)]
    atomic_json(directory / "maze-relay.ipynb", {"nbformat": 4, "nbformat_minor": 4, "cells": cells,
                "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}}})
    atomic_json(directory / "dataset/packet.json", packet, indent=None)
    if kernel:
        atomic_json(directory / "kernel-metadata.json", {
            "id": kernel, "title": kernel.split("/")[1].replace("-", " ").title(), "code_file": "maze-relay.ipynb",
            "language": "python", "kernel_type": "notebook", "is_private": True,
            "enable_gpu": False, "enable_internet": False, "dataset_sources": [dataset],
            "competition_sources": [], "kernel_sources": [],
        })
        atomic_json(directory / "dataset/dataset-metadata.json", {
            "id": dataset, "title": "Maze Relay evaluation cases", "licenses": [{"name": "other"}],
        })


def verify_result(registry, ledger, packet, raw, policy):
    selected_ids = [case["id"] for case in packet["cases"]]
    expected, edition, task, selected, models = make_packet(
        registry, ledger, packet["seal"], packet["mode"], selected_ids, policy)
    if packet != expected:
        raise ValueError("Packet contents, runner, or current policy differ from the sealed export")
    result = NotebookResult.model_validate(raw)
    if result.packet != expected["packet"]:
        raise ValueError("Notebook receipts belong to a different packet")
    rows = {}
    for row in result.results:
        key = (row.case, row.model)
        if key in rows:
            raise ValueError("Duplicate case and model receipt")
        rows[key] = row
    if rows.keys() != {(case.id, model.id) for case in selected for model in models}:
        raise ValueError("Notebook receipts must cover every sealed case and model exactly once")

    receipts, cases, pairs = [], [], Counter()
    scores = {model.id: {"total": len(selected), "verified": 0, "reported_within_budget": 0}
              for model in models}
    for ordinal, case in enumerate(selected):
        value, reference = task.prepare(case.input, case.expected)
        cases.append({"id": case.id, "input": value, "group": case.group})
        passed = []
        for model in models:
            row = rows[case.id, model.id]
            if row.error and row.prediction is not None:
                raise ValueError("A failed notebook adapter cannot submit a prediction")
            verdict = ({"verified": False, "output": None, "reason": row.error} if row.error else
                       task.verify(value, row.prediction, reference).model_dump(exclude_none=True))
            if verdict["verified"]:
                passed.append(model.id)
                score = scores[model.id]
                score["verified"] += 1
                score["reported_within_budget"] += row.duration_ms <= edition.budget_ms
            receipt = {"case": case.id, "group": case.group, "model": model.id, "revision": model.revision,
                       "verifier": task.revision, "budget_ms": edition.budget_ms, "duration_ms": row.duration_ms,
                       **verdict}
            receipts.append({"ordinal": ordinal, "model": model.id, "state": "complete", "result": receipt})
        if packet["mode"] == "head-to-head":
            pairs["both-verified" if len(passed) == 2 else passed[0] if passed else "neither-verified"] += 1

    for model_id, score in scores.items():
        times = sorted(item["result"]["duration_ms"] for item in receipts if item["model"] == model_id)
        score["p95"] = times[math.ceil(.95 * len(times)) - 1]
    body = {"source_seal": packet["seal"], "packet": packet["packet"], "mode": packet["mode"],
            "policy_digest": packet["policy_digest"], "provenance": "notebook-reported-adapters-and-timings",
            "verification": "local-task-verifier", "native_exposures": 0, "duels": dict(pairs),
            "receipt_digest": fingerprint([rows[case.id, model.id].model_dump(mode="json")
                                           for case in selected for model in models])}
    return {"seal": fingerprint(body), "source": body, "counts": {"complete": len(receipts)},
            "edition": edition.model_dump(mode="json", exclude={"cases"}), "models": {m.id:m.public() for m in models},
            "scores": scores, "total": len(cases), "offset": 0, "cases": cases, "receipts": receipts}


def read_document(path):
    if path.stat().st_size > MAX_JSON:
        raise ValueError("Notebook artifact exceeds the 48 MiB ingestion limit")
    return json.loads(path.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("init", help="Create a disabled Flagsmith gate in an existing environment")
    example = sub.add_parser("example", help="Write the bundled public Maze-Hard baseline manifest")
    example.add_argument("--output", type=Path, required=True)
    prepare = sub.add_parser("prepare")
    prepare.add_argument("seal")
    prepare.add_argument("--mode", choices=["benchmark", "head-to-head"], default="benchmark")
    prepare.add_argument("--case", action="append")
    prepare.add_argument("--output", type=Path, required=True)
    prepare.add_argument("--kernel")
    prepare.add_argument("--dataset")
    verify = sub.add_parser("verify")
    verify.add_argument("packet", type=Path)
    verify.add_argument("predictions", type=Path)
    verify.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == "example":
            artifact = read_document(ROOT / "web/data/eval/maze-full-holdout.json")
            edition = Edition.model_validate({
                "id": "kaggle-maze-baselines", "title": "Kaggle bridge Maze-Hard baselines", "task": "maze",
                "verifier": "maze-any-shortest-v1", "budget_ms": 2000, "visibility": "public",
                "source": artifact["edition"]["source"], "cases": artifact["cases"][:24],
                "models": ["kaggle-bfs", "kaggle-astar"],
            })
            Registry().select(edition)
            atomic_json(args.output, edition.model_dump(mode="json"))
            print(json.dumps({"id": edition.id, "cases": len(edition.cases)}))
            return
        if args.action == "init":
            control = Platform()
            outcome = feature(control, KAGGLE_FLAG, KAGGLE_DEFAULT.model_dump_json())
            print(json.dumps({"flag": KAGGLE_FLAG, "id": outcome["id"]}))
            return
        policy = kaggle_policy()
        registry, ledger = Registry(), Ledger()
        if args.action == "prepare":
            packet, *_ = make_packet(registry, ledger, args.seal, args.mode, args.case, policy)
            write_bundle(packet, args.output, kernel=args.kernel, dataset=args.dataset)
            report = {"packet": packet["packet"], "cases": len(packet["cases"]), "models": len(packet["models"])}
        else:
            packet, raw = read_document(args.packet), read_document(args.predictions)
            report_file = verify_result(registry, ledger, packet, raw, policy)
            atomic_json(args.output, report_file, indent=None)
            report = {"seal": report_file["seal"], "verified": report_file["scores"],
                      "duels": report_file["source"]["duels"], "native_exposures": 0}
        print(json.dumps(report, separators=(",", ":")))
    except (KeyError, TypeError, ValueError, OSError) as error:
        parser.exit(2, f"Kaggle bridge rejected the operation ({type(error).__name__}). Inspect the packet, "
                       "predictions, registered edition, and Flagsmith gate.\n" if not isinstance(error, ValueError)
                       else "Kaggle bridge rejected the operation. " + str(error).splitlines()[0][:200] + "\n")


if __name__ == "__main__":
    main()
