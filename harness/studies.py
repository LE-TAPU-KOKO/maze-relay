"""Versioned native study specifications and deterministic research workloads."""
from collections import deque
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
import random

from .evaluation import perturb
from .tasks import grid_id, neighbours, puzzles


@dataclass(frozen=True)
class Study:
    title: str
    flag: str
    control: str
    candidate: str
    variant: str
    count: int
    seed: int
    population: str
    hypothesis: str


STUDIES = {
    "aa": Study("A/A · Instrument calibration", "calibration_route", "wsp", "wsp", "replica",
                200, 20261129, "train", "Identical models have equal timely verified solve rates."),
    "ab": Study("A/B · Maze release", "solver_route", "hrm", "wsp", "weight_written",
                800, 20261129, "test", "Weight-written inference improves timely verified solves by at least five percentage points."),
    "iteration-budget": Study(
        "A/B · Iteration budget", "maze_iteration_route", "wsp", "wsp128", "loops_128",
        144, 2601130, "generated-v1",
        "A 128-loop cap reduces serving latency, with a loss of verified solves concentrated on longer paths.",
    ),
    "paper-traffic": Study(
        "A/B · Paper holdout traffic", "paper_holdout_route", "hrm", "wsp", "weight_written",
        24, 2601132, "fresh-holdout-v1",
        "On unseen Maze-Hard rows, measure verified completion, fallbacks and latency under paced simulated arrivals.",
    ),
    "wall-shift": Study(
        "A/B · Wall shift", "maze_wall_shift_route", "hrm", "wsp", "weight_written",
        144, 2601131, "held-out-shift-v1",
        "LoopedWSP improves verified solves by at least five percentage points on previously unused wall-shifted inputs.",
    ),
}
LEGACY = frozenset(("aa", "ab"))


def generated_maze(seed, long_route, *, side=30, band=None):
    """Create a perfect 30x30 maze with an open path in a specific distance band."""
    rng = random.Random(seed)
    for _ in range(32):
        grid = ["#"] * (side * side)
        start = side + 1
        grid[start] = " "
        stack = [start]
        while stack:
            cell = stack[-1]
            y, x = divmod(cell, side)
            choices = [
                ny * side + nx for ny, nx in ((y-2,x),(y+2,x),(y,x-2),(y,x+2))
                if 1 <= ny <= side - 3 and 1 <= nx <= side - 3 and grid[ny * side + nx] == "#"
            ]
            if choices:
                nxt = rng.choice(choices)
                grid[(cell+nxt)//2] = grid[nxt] = " "
                stack.append(nxt)
            else:
                stack.pop()
        start = rng.choice([i for i, char in enumerate(grid) if char == " "])
        dist = {start:0}
        queue = deque([start])
        while queue:
            cell = queue.popleft()
            for nxt in neighbours(cell, side):
                if grid[nxt] == " " and nxt not in dist:
                    dist[nxt] = dist[cell]+1
                    queue.append(nxt)
        low, high = band or ((94, 154) if long_route else (38, 53))
        targets = [cell for cell, distance in dist.items() if low <= distance <= high]
        if targets:
            goal = rng.choice(targets)
            grid[start], grid[goal] = "S", "G"
            return "".join(grid)
    raise RuntimeError("Could not construct a maze in the requested distance band")


def cases_for(phase,count,seed):
    study=STUDIES[phase]
    if study.population=="generated-v1":
        indices=list(range(count))
    else:
        rows=puzzles("train" if phase=="aa" else "test")
        indices=list(range(len(rows)))
        if phase in {"wall-shift", "paper-traffic"}:
            original=STUDIES["ab"]
            reserved={i["row"] for i in schedule_for("ab",original.count,original.seed)}
            unused=[i for i in indices if i not in reserved]
            # Exclude the six clean rows already used in the published paired diagnostic.
            reserved_eval=set(random.Random(74019).sample(unused,6))
            indices=[i for i in unused if i not in reserved_eval]
        if phase=="paper-traffic":
            previous=STUDIES["wall-shift"]
            reserved_shift={i["row"] for i in schedule_for("wall-shift",previous.count,previous.seed)}
            indices=[i for i in indices if i not in reserved_shift]
        random.Random(seed).shuffle(indices)
    if not 1 <= count <= len(indices):
        raise ValueError("Sample count must fit the selected population")
    for i,row in enumerate(indices[:count]):
        label="paced_holdout" if phase=="paper-traffic" else None
        if study.population=="generated-v1":
            long=i%2==1
            board=generated_maze(seed+row,long)
            label="long" if long else "short"
        else:
            board=rows[row]["question"]
            if phase=="wall-shift":
                board=perturb(board,seed+row,count=8)
                label="eight_wall_openings"
        case={"identity":f"{phase}-{seed}-{i:04}","row":row,"puzzle":grid_id(board)}
        if label:
            case["stratum"]=label
        yield case,board


def schedule_for(phase,count,seed):
    return [case for case,_ in cases_for(phase,count,seed)]


def schedule_digest(schedule):
    return hashlib.sha256(json.dumps(schedule,sort_keys=True).encode()).hexdigest()


@lru_cache(maxsize=len(STUDIES)-len(LEGACY))
def enrolled_cases(phase):
    if phase in LEGACY:
        raise ValueError("Expected a registered research workload")
    study=STUDIES[phase]
    return {case["identity"]: case["puzzle"] for case in schedule_for(phase, study.count, study.seed)}
