"""Adapters for the cross-task starter and separately released paper checkpoints."""
import ast
from hashlib import sha256
import importlib.util
from pathlib import Path
import re
import sys
import time

import numpy as np

from harness.tasks import ARTIFACTS


BINS = 1024
INTENT = ARTIFACTS / "universal" / "intent-models.npz"


def features(text, character=False):
    text = text.casefold()
    terms = re.findall(r"[a-z0-9]+",text)
    if character:
        text = " " + " ".join(terms) + " "
        terms = terms + [text[i:i+3] for i in range(len(text)-2)]
    indices = [int.from_bytes(sha256(token.encode()).digest()[:4], "little") % BINS for token in terms]
    return np.bincount(indices,minlength=BINS).astype(np.float32)


class IntentWord:
    def __init__(self):
        with np.load(INTENT, allow_pickle=False) as archive:
            self.weights = archive["word"]
            self.prior = archive["prior"]

    def infer(self, value, deadline):
        return int(np.argmax(self.weights @ features(value) + self.prior)), 1


class IntentCharacter:
    def __init__(self):
        with np.load(INTENT, allow_pickle=False) as archive:
            self.weights = archive["character"]

    def infer(self, value, deadline):
        vector = np.log1p(features(value, character=True))
        norm = max(float(np.linalg.norm(vector)),1)
        return int(np.argmax(self.weights @ (vector / norm))), 1


def paper_runner(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CompactMaze:
    checkpoint = "maze_size_1k"

    def __init__(self):
        root = ARTIFACTS / "LoopedWSP/weights/more_networks"
        self.runner = paper_runner(root/"runner"/"looped.py", "upstream_compact")
        directory = root/self.checkpoint
        self.network = self.runner.load(str(directory))
        self.tokenizer = self.runner.load_tokenizer(str(directory))

    def infer(self, grid, deadline):
        side = 30
        if len(grid) != side * side:
            raise ValueError("The compact checkpoint accepts 30×30 grids")
        text = "\n".join(grid[i:i+side] for i in range(0,len(grid),side))
        result, info = self.runner.run(self.network, self.tokenizer, text)
        return "".join(line.ljust(side) for line in result.splitlines()), info["R"]


class CompactMaze4359(CompactMaze):
    checkpoint = "maze_size_5k"


class CompactMaze4380(CompactMaze):
    checkpoint = "maze_size_10k"


class CompactMaze7682(CompactMaze):
    checkpoint = "maze_size_20k"


class CompactMaze8876(CompactMaze):
    checkpoint = "maze_size_40k"


class WrittenSudoku:
    def __init__(self):
        root = ARTIFACTS / "LoopedWSP/weights/more_networks"
        self.runner = paper_runner(root/"runner"/"looped.py", "upstream_sudoku")
        directory = root/"sudoku_extreme"
        self.network = self.runner.load(str(directory))
        self.tokenizer = self.runner.load_tokenizer(str(directory))

    def infer(self, grid, deadline):
        prompt = "Solve this Sudoku:\n" + "\n".join(grid[i:i+9] for i in range(0,81,9)) + "\n"
        result, info = self.runner.run(self.network, self.tokenizer, prompt, backend="torch32")
        return "".join(c for c in result if c in "123456789"), info["R"]


class WrittenHanoi:
    def __init__(self):
        root = ARTIFACTS / "LoopedWSP/weights"
        self.runner = paper_runner(root/"run.py","upstream_hanoi")
        self.network = self.runner.load("hanoi")

    def infer(self, disks, deadline):
        io = self.network["cfg"]["io"]
        result = self.runner.generate(self.network,self.runner.prompt("hanoi",io,disks))
        return [list(ast.literal_eval(io["vocab"][i])) for i in result], len(result) * 2


class ClassicalHanoi:
    def infer(self, disks, deadline):
        moves = []

        def move(size, start, end, spare):
            if size:
                if time.monotonic() > deadline:
                    raise TimeoutError()
                move(size - 1, start, spare, end)
                moves.append([size,start,end])
                move(size - 1, spare, end, start)

        move(disks,0,2,1)
        return moves, len(moves)
