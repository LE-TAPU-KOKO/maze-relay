"""The verifier runs independently of the model adapters."""
import csv
import hashlib
import heapq
import math
import os
from collections import deque
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = Path(os.getenv("MODEL_ASSETS", ROOT / ".local/references"))
STATE = Path(os.getenv("HARNESS_STATE", ROOT / ".runtime"))
SYMBOLS = "# SGo"


def normalize(raw: str) -> str:
    lines = raw.replace("\r\n", "\n").removesuffix("\n").split("\n")
    grid = "".join(lines)
    side = math.isqrt(len(grid))
    if (not 3 <= side <= 40 or side * side != len(grid)
            or (len(lines) > 1 and any(len(line) != side for line in lines))):
        raise ValueError("Supply a square grid between 3 and 40 cells per side.")
    if set(grid) - set("# SG123456789") or grid.count("S") != 1 or grid.count("G") != 1:
        raise ValueError("Use spaces, # walls or terrain costs 1–9 with exactly one S and one G.")
    return grid


def neighbours(pos, side):
    y, x = divmod(pos, side)
    if y: yield pos - side
    if y + 1 < side: yield pos + side
    if x: yield pos - 1
    if x + 1 < side: yield pos + 1


def shortest(grid):
    start, goal = grid.index("S"), grid.index("G")
    side = math.isqrt(len(grid))
    if any(c.isdigit() for c in grid):
        return least_cost(grid,start,goal,side)
    previous = {start: None}
    queue = deque([start])
    while queue:
        cell = queue.popleft()
        if cell == goal:
            path = []
            while cell is not None:
                path.append(cell)
                cell = previous[cell]
            return path[::-1]
        for nxt in neighbours(cell, side):
            if grid[nxt] != "#" and nxt not in previous:
                previous[nxt] = cell
                queue.append(nxt)
    return []


def least_cost(grid,start,goal,side):
    queue=[(0,start)]
    costs={start:0}
    parents={start:None}
    while queue:
        cost,pos=heapq.heappop(queue)
        if cost!=costs[pos]:continue
        if pos==goal:
            path=[]
            while pos is not None:
                path.append(pos)
                pos=parents[pos]
            return path[::-1]
        for nxt in neighbours(pos,side):
            cell=grid[nxt]
            if cell=="#":continue
            candidate=cost+(int(cell) if cell.isdigit() else 1)
            if candidate<costs.get(nxt,math.inf):
                costs[nxt]=candidate
                parents[nxt]=pos
                heapq.heappush(queue,(candidate,nxt))
    return []


def verify(grid, prediction, optimum):
    if len(prediction) != len(grid) or any(a != b and (a, b) != (" ", "o")
                                         for a, b in zip(grid, prediction)):
        return [], "invalid_grid"
    # Shortest paths cannot contain a shortcut edge between nonconsecutive cells.
    marked = {i for i, c in enumerate(prediction) if c in "SoG"}
    path = [grid.index("S")]
    visited = set(path)
    side = math.isqrt(len(grid))
    while path[-1] != grid.index("G"):
        choices = [n for n in neighbours(path[-1], side) if n in marked and n not in visited]
        if len(choices) != 1:
            return [], "broken_or_branched_path"
        path.append(choices[0])
        visited.add(choices[0])
    if visited != marked or len(path) != len(optimum):
        return [], "nonoptimal_or_disconnected"
    return path, "verified"


@lru_cache(maxsize=2)
def puzzles(split):
    if split not in {"train", "test"}:
        raise ValueError("unknown split")
    with (ARTIFACTS / "maze-30x30" / f"{split}.csv").open(newline="") as stream:
        return list(csv.DictReader(stream))


def grid_id(grid):
    return hashlib.sha256(grid.encode("ascii")).hexdigest()[:16]
