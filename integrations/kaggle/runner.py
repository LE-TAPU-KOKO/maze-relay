"""Portable Kaggle-side receipt collector. This file is embedded in the notebook."""
from collections import deque
from heapq import heappop, heappush
import hashlib
import json
import math
from pathlib import Path
from time import perf_counter


def packet_id(body):
    raw = json.dumps(body, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def run_packet(packet, adapters, destination):
    body = {key: value for key, value in packet.items() if key != "packet"}
    if packet.get("version") != 1 or packet_id(body) != packet.get("packet"):
        raise ValueError("Invalid evaluation packet")
    if set(adapters) != set(packet["models"]):
        raise ValueError("Bind exactly one inference callable to each packet model ID")
    results = []
    for case in packet["cases"]:
        # Alternate arm order across cases to reduce systematic first-run timing bias.
        model_ids = list(packet["models"])
        if len(results) // len(model_ids) % 2:
            model_ids.reverse()
        for model in model_ids:
            started = perf_counter()
            try:
                prediction = adapters[model](case["input"])
                duration_ms = (perf_counter() - started) * 1000
                json.dumps(prediction, allow_nan=False)
                error = None
            except Exception:
                duration_ms = (perf_counter() - started) * 1000
                prediction = None
                error = "adapter-error"
            results.append({"case": case["id"], "model": model, "prediction": prediction,
                            "duration_ms": round(duration_ms, 3), "error": error})
    result = {"version": 1, "packet": packet["packet"], "results": results}
    Path(destination).write_text(json.dumps(result, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    return len(results)


def neighbours(cell, side):
    row, col = divmod(cell, side)
    if col > 0:
        yield cell - 1
    if row > 0:
        yield cell - side
    if col + 1 < side:
        yield cell + 1
    if row + 1 < side:
        yield cell + side


def mark_route(grid, parents, goal):
    if goal not in parents:
        return grid
    output = list(grid)
    cell = parents[goal]
    while parents[cell] is not None:
        output[cell] = "o"
        cell = parents[cell]
    return "".join(output)


def breadth_first(grid):
    side = math.isqrt(len(grid))
    start, goal = grid.index("S"), grid.index("G")
    pending = deque([start])
    parents = {start: None}
    while pending:
        cell = pending.popleft()
        if cell == goal:
            break
        for nxt in neighbours(cell, side):
            if grid[nxt] != "#" and nxt not in parents:
                parents[nxt] = cell
                pending.append(nxt)
    return mark_route(grid, parents, goal)


def a_star(grid):
    side = math.isqrt(len(grid))
    start, goal = grid.index("S"), grid.index("G")
    goal_row, goal_col = divmod(goal, side)
    pending = [(0, 0, start)]
    cost = {start: 0}
    parents = {start: None}
    while pending:
        _, steps, cell = heappop(pending)
        if steps != cost[cell]:
            continue
        if cell == goal:
            break
        for nxt in neighbours(cell, side):
            if grid[nxt] == "#" or cost.get(nxt, len(grid)) <= steps + 1:
                continue
            cost[nxt] = steps + 1
            parents[nxt] = cell
            row, col = divmod(nxt, side)
            heappush(pending, (steps + 1 + abs(row - goal_row) + abs(col - goal_col), steps + 1, nxt))
    return mark_route(grid, parents, goal)


BASELINES = {"kaggle-bfs": breadth_first, "kaggle-astar": a_star}
