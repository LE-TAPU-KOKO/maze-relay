"""Published task verifiers. Expected labels stay on the evaluator side."""
import math

from harness.tasks import normalize, shortest, verify
from .contracts import Verdict
from .registry import Task


def maze_input(value, expected):
    if not isinstance(value, str):
        raise ValueError("A maze input must be a string")
    side = math.isqrt(len(value))
    if side in {60, 100} and side * side == len(value) and set(value) <= set("# SG") and value.count("S") == value.count("G") == 1:
        grid = value
    else:
        grid = normalize(value)
    if any(c.isdigit() for c in grid):
        raise ValueError("This benchmark supports unweighted paths")
    path = shortest(grid)
    if not path:
        raise ValueError("The goal is unreachable")
    if expected is not None:
        if not isinstance(expected, str) or not verify(grid, expected, path)[0]:
            raise ValueError("The canonical answer has to be a verified shortest path")
    return grid, (path, expected)


def maze_score(grid, output, reference):
    shortest_path, canonical = reference
    checks = {"canonical_exact": output == canonical} if canonical is not None else None
    if not isinstance(output, str):
        return Verdict(verified=False, reason="invalid-output", checks=checks)
    path, reason = verify(grid, output, shortest_path)
    return Verdict(verified=bool(path), reason=reason.replace("_", "-"), output=path or None, checks=checks)


def intent_input(value, expected):
    if not isinstance(value, str) or not 2 <= len(value.strip()) <= 600:
        raise ValueError("Supply a short customer request")
    if not isinstance(expected, int) or isinstance(expected, bool) or not 0 <= expected < 77:
        raise ValueError("Supply the Banking77 reference label ID")
    return value.strip(), expected


def intent_score(value, output, expected):
    if type(output) is not int or not 0 <= output < 77:
        return Verdict(verified=False, reason="invalid-output")
    return Verdict(verified=output == expected, reason="verified" if output == expected else "label-mismatch",
                   output={"label": output})


def sudoku_input(value, expected):
    if not isinstance(value, str) or len(value) != 81 or set(value) - set("0123456789"):
        raise ValueError("Supply 81 digits with 0 for blank cells")
    if expected is not None and not sudoku_score(value, expected, None).verified:
        raise ValueError("Invalid Sudoku reference")
    return value, expected


def sudoku_score(value, output, expected):
    if not isinstance(output, str) or len(output) != 81:
        return Verdict(verified=False, reason="invalid-output")
    rows = [output[i:i + 9] for i in range(0, 81, 9)]
    groups = rows + list(zip(*rows)) + [
        [rows[y + i][x + j] for i in range(3) for j in range(3)]
        for y in range(0, 9, 3) for x in range(0, 9, 3)
    ]
    correct = all(set(group) == set("123456789") for group in groups)
    correct &= all(q == "0" or q == a for q, a in zip(value, output))
    correct &= expected is None or output == expected
    return Verdict(verified=correct, reason="verified" if correct else "invalid-solution",
                   output=output if set(output) <= set("123456789") else None)


def hanoi_input(value, expected):
    if type(value) is not int or not 1 <= value <= 16:
        raise ValueError("Hanoi accepts 1 to 16 disks in the interactive worker")
    return value, 2 ** value - 1


def hanoi_score(value, output, expected):
    if not isinstance(output, list) or len(output) != expected:
        return Verdict(verified=False, reason="wrong-move-count")
    towers = [list(range(value, 0, -1)), [], []]
    for move in output:
        if not isinstance(move, list) or len(move) != 3 or any(type(i) is not int for i in move):
            return Verdict(verified=False, reason="invalid-output")
        disk, start, end = move
        if not (0 <= start < 3 and 0 <= end < 3 and start != end):
            return Verdict(verified=False, reason="illegal-move")
        if towers[start][-1:] != [disk] or (towers[end] and towers[end][-1] < disk):
            return Verdict(verified=False, reason="illegal-move")
        towers[end].append(towers[start].pop())
    done = towers[2] == list(range(value, 0, -1))
    return Verdict(verified=done, reason="verified" if done else "wrong-goal", output=output if done else None)


MAZE = Task("maze", "Maze routing", "maze-any-shortest-v1", "maze", maze_input, maze_score, {"type": "string"}, {"type": "array"})
INTENT = Task("intent", "Banking intent routing", "banking77-label-v1", "intent", intent_input, intent_score, {"type": "string"}, {"type": "integer"})
SUDOKU = Task("sudoku", "Sudoku", "sudoku-constraints-v1", "sudoku", sudoku_input, sudoku_score, {"type": "string"}, {"type": "string"})
HANOI = Task("hanoi", "Tower of Hanoi", "hanoi-legal-optimal-v1", "hanoi", hanoi_input, hanoi_score, {"type": "integer"}, {"type": "array"})
