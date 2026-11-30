"""Run independently verified probes of the released LoopedWSP checkpoints."""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import math
from pathlib import Path
import random
import re
import subprocess
import sys
import time

from harness.models import WeightWritten
from harness.studies import generated_maze
from harness.tasks import ARTIFACTS, ROOT, grid_id, puzzles, shortest, verify
from .platform import atomic_json

WEIGHTS = ARTIFACTS / "LoopedWSP" / "weights"
EXTRAS = WEIGHTS / "more_networks"
LOCK = ROOT / "docs" / "plans" / "paper-artifacts.lock.json"


def fetch():
    from .assets import fetch as download
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(download, json.loads(LOCK.read_text(encoding="utf-8"))))


def maze_rows(sizes, count, timeout):
    model = WeightWritten()
    for side in sizes:
        inputs = ([(i, puzzles("test")[i]["question"]) for i in random.Random(74021).sample(range(len(puzzles("test"))), count)]
                  if side == 30 else [(i, generated_maze(i, True, side=side, band=(2 * side, 4 * side)))
                                      for i in range(1, count + 1)])
        for row, grid in inputs:
            start = time.monotonic()
            try:
                prediction, iterations = model.infer(grid, start + timeout)
                path, reason = verify(grid, prediction, shortest(grid))
            except TimeoutError:
                path, iterations, reason = [], None, "budget_exhausted"
            yield {"size": side, "fixture": row, "puzzle": grid_id(grid), "ms": round((time.monotonic()-start)*1000, 2),
                   "iterations": iterations, "verified_moves": len(path) - 1 if path else None,
                   "verdict": reason, "grid": grid, "path": path}


def hanoi_valid(disks, moves):
    towers = [list(range(disks, 0, -1)), [], []]
    for disk, source, target in moves:
        if not (0 <= source < 3 and 0 <= target < 3 and source != target):
            return False
        if towers[source][-1:] != [disk] or (towers[target] and towers[target][-1] < disk):
            return False
        towers[target].append(towers[source].pop())
    return len(moves) == 2 ** disks - 1 and towers[2] == list(range(disks, 0, -1))


def hanoi_rows():
    spec = importlib.util.spec_from_file_location("upstream_runner", WEIGHTS / "run.py")
    reference = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference)
    model = reference.load("hanoi")
    io = model["cfg"]["io"]
    for disks in (3, 6, 8):
        start = time.monotonic()
        tokens = reference.prompt("hanoi", io, disks)
        output = reference.generate(model, tokens)
        moves = [ast.literal_eval(io["vocab"][step]) for step in output]
        yield {"disks": disks, "moves": len(moves), "minimal": 2**disks-1,
               "verified": hanoi_valid(disks,moves), "ms": round((time.monotonic()-start)*1000,2)}


def sudoku_valid(question, answer):
    if len(question) != 81 or len(answer) != 81 or any(q not in "0." and q != a for q,a in zip(question,answer)):
        return False
    rows = [answer[i:i+9] for i in range(0,81,9)]
    columns = zip(*rows)
    boxes = ([rows[y+i][x+j] for i in range(3) for j in range(3)]
             for y in range(0,9,3) for x in range(0,9,3))
    return all(set(unit) == set("123456789") for unit in (*rows, *columns, *boxes))


def upstream_example(key, timeout):
    directory = EXTRAS / key
    fixture = directory / "example_input.txt"
    start = time.monotonic()
    try:
        result = subprocess.run([sys.executable, str(EXTRAS/"runner"/"looped.py"), str(directory), str(fixture)],
                                capture_output=True, encoding="utf-8", timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"verdict": "budget_exhausted", "ms": round((time.monotonic()-start)*1000,2)}
    if result.returncode:
        raise RuntimeError(f"Official runner failed: {result.stderr[-350:]}")
    facts = json.loads(result.stderr.splitlines()[-1])
    observed = result.stdout
    raw = fixture.read_text(encoding="utf-8")
    if key == "sudoku_extreme":
        question = "".join(re.findall(r"(?m)^[0-9.]{9}$", raw))
        answer = "".join(c for c in observed if c in "123456789")
        passed = sudoku_valid(question, answer)
    else:
        rows = raw.splitlines()
        grid = "".join(line.ljust(len(rows)) for line in rows)
        output = "".join(line.ljust(len(rows)) for line in observed.splitlines())
        _, reason = verify(grid, output, shortest(grid))
        passed = reason == "verified"
    return {"verdict": "verified" if passed else "verification_failed", "runner": facts,
            "ms": round((time.monotonic()-start)*1000,2)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", choices=["fetch", "maze-scale", "hanoi", "sudoku", "compact"])
    parser.add_argument("--count",type=int,default=1,help="Cases per maze size")
    parser.add_argument("--sizes",nargs="+",type=int,default=[30,60,100])
    parser.add_argument("--timeout",type=float,default=120)
    parser.add_argument("--output",type=Path)
    args = parser.parse_args()
    if args.probe == "fetch":
        fetch()
        return
    if not 1 <= args.count <= 1000 or not set(args.sizes) <= {30,60,100}:
        parser.error("Choose 1 to 1000 cases and sizes from 30, 60 and 100")
    if args.probe == "maze-scale":
        rows = list(maze_rows(args.sizes,args.count,args.timeout))
    elif args.probe == "hanoi":
        rows = list(hanoi_rows())
    else:
        rows = [upstream_example("sudoku_extreme" if args.probe=="sudoku" else "maze_size_1k",args.timeout)]
    report = {"probe": args.probe, "type": "independent_sample", "results": rows}
    if args.output:
        atomic_json(args.output,report)
    print(json.dumps(report | {"results":[{k:v for k,v in row.items() if k not in {"grid","path"}} for row in rows]},indent=2))


if __name__ == "__main__":
    main()
