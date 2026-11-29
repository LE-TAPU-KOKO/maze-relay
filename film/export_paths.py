"""Build a redacted animation fixture from the original local request receipts."""
import argparse
import json
from pathlib import Path
import sqlite3

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parent / "evidence"

def read(name):
    return json.loads((EVIDENCE / name).read_text(encoding="utf-8-sig"))

def export(database):
    active = read("media/active-requests.json")
    match = read("media/arena-match.json")
    before, after = (read(f"{when}-promotion.json") for when in ("before", "after"))
    sla = [r for r in read("sla-routing.json")["readbacks"] if "id" in r][:2]
    anchors = {
        "control": active[0],
        "candidate": active[1],
        "arena": match,
        "before": before,
        "after": after,
        "standard": sla[0],
        "strict": sla[1],
    }
    records = {}
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as connection:
        for name, anchor in anchors.items():
            value = connection.execute("SELECT receipt FROM runs WHERE id=?", (anchor["id"],)).fetchone()
            if not value:
                raise ValueError(f"Missing recorded {name} request")
            records[name] = json.loads(value[0])

    puzzles = {r["puzzle"] for r in records.values()}
    if len(puzzles) != 1:
        raise ValueError("Expected all recorded runs to use the same maze")
    paths = {}
    for name, receipt in records.items():
        paths[name] = {a["model"]: a["path"] for a in receipt["arena"]} if name == "arena" else receipt["path"]
        if not paths[name]:
            raise ValueError(f"No verified path in {name} receipt")
    distinct_paths = []
    def reference(path):
        if path not in distinct_paths:
            distinct_paths.append(path)
        return distinct_paths.index(path)
    for name, path in paths.items():
        paths[name] = {key: reference(value) for key, value in path.items()} if isinstance(path, dict) else reference(path)
    return {"puzzle_hash": puzzles.pop(), "source_request_ids": {name: r["id"] for name, r in anchors.items()},
            "path_indices": distinct_paths, "paths_by_shot": paths}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    data = export(args.database)
    (HERE / "request-paths.json").write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
