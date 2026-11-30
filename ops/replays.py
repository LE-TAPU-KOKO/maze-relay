"""Export finished paired runs and scored public-dataset inputs without participant records."""
import csv
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from harness.studies import STUDIES
from harness.tasks import ROOT, STATE, grid_id, shortest, verify
from .platform import atomic_json

EDITIONS = {"reference-v1": "paired-evaluation.json", "budget-v1": "paired-iteration.json"}
DATA = ROOT / "web" / "data" / "cases"


def checked_path(grid, path):
    if path:
        selected = set(path[1:-1])
        mask = "".join("o" if i in selected else cell for i, cell in enumerate(grid))
        if verify(grid, mask, shortest(grid))[0] != path:
            raise ValueError("Archived path failed independent verification")
    return path


def paired_receipts(connection, report):
    for observation in report["receipts"]:
        row = connection.execute("SELECT receipt FROM runs WHERE id=?", (observation["request"],)).fetchone()
        if not row:
            raise ValueError(f'Missing recorded benchmark match {observation["request"]}')
        receipt = json.loads(row[0])
        grid = receipt["grid"]
        if (receipt["mode"] != "arena" or receipt["enrolled"] or receipt["status"] != "complete"
                or grid_id(grid) != observation["puzzle"] or receipt["winner"] != observation["winner"]):
            raise ValueError("Archived receipt does not match the paired report")
        arms = []
        for expected, arm in zip(observation["arena"], receipt["arena"], strict=True):
            fields = {key: arm[key] for key in ("model", "reason", "iterations", "model_ms")}
            if fields != expected:
                raise ValueError("Recorded verdict differs from the paired report")
            arms.append({**fields, "path": checked_path(grid, arm["path"])})
        yield {"id": observation["request"], "grid": grid, "puzzle": observation["puzzle"],
               "family": observation["family"], "row": observation["row"], "winner": receipt["winner"],
               "winner_reason": receipt["winner_reason"], "arena": arms}


def scored_receipts(connection, phase, source):
    records = {
        r["identity"]: r for raw, in connection.execute(
            "SELECT receipt FROM runs WHERE json_extract(receipt,'$.phase')=? "
            "AND json_extract(receipt,'$.enrolled')=1 AND who GLOB 'sim-*'", (phase,)
        ) if (r := json.loads(raw))["status"] == "complete"
    }
    with source.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            record = records.get("sim-" + row["synthetic_identity"])
            if not record:
                raise ValueError(f"Missing archived scoring request for {phase}")
            grid = record["grid"]
            if grid_id(grid) != row["puzzle_sha256_prefix"] or record["variant"] != row["variant"]:
                raise ValueError("Scoring receipt differs from the published dataset row")
            yield {"puzzle": record["puzzle"], "grid": grid, "row": int(row["dataset_row"]),
                   "family": row.get("stratum"), "variant": record["variant"],
                   "assigned": record["assigned"], "served": record["served"], "reason": record["reason"],
                   "ms": record["ms"], "iterations": record["iterations"], "converted": record["converted"],
                   "path": checked_path(grid, record["path"])}


def export(database=None, target=DATA, evidence=ROOT/"evidence"):
    target.mkdir(parents=True, exist_ok=True)
    index = {"benchmarks": {}, "studies": {}}
    database = database or STATE/"runs.sqlite3"
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        groups = (
            ("benchmarks", key, paired_receipts(connection, json.loads((evidence / file).read_text(encoding="utf-8"))))
            for key, file in EDITIONS.items() if (evidence / file).exists()
        )
        studies = (
            ("studies", phase, scored_receipts(connection, phase, evidence / f"{phase}-receipts.csv"))
            for phase in STUDIES if (evidence / f"{phase}-receipts.csv").exists()
        )
        for section, key, observations in (*groups, *studies):
            records = list(observations)
            pages = []
            for start in range(0, len(records), 32):
                file = f"{key}-{start // 32:02}.json"
                atomic_json(target / file, records[start:start + 32], indent=None)
                pages.append(file)
            index[section][key] = {"count": len(records), "pages": pages}
    atomic_json(target / "index.json", index)
    return index


if __name__ == "__main__":
    export()
