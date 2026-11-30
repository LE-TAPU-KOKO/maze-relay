"""Build pinned research editions and train the Banking77 starter on train data only."""
import argparse
import csv
import hashlib
from itertools import islice
import json
from pathlib import Path
import random

import numpy as np

from harness.eval.adapters import BINS, features
from harness.tasks import ARTIFACTS, ROOT, puzzles
from .platform import atomic_json

DATA = ARTIFACTS/"universal"
SRC = "https://huggingface.co/datasets/PolyAI/banking77/tree/1846984189f2bc0ac51c6fc3a600fa9e1714e0c6"
BANK = {"train":"8dc89b87a188509c42cce5a086e8f7c1ff4a225bdd9ae3f23e6cdfa5806e363a",
        "test":"1f40f777c33f0edfa6c530ff84fe2878db6490838c12d22d036f626948905341"}
SUDOKU = "https://huggingface.co/datasets/sapientinc/sudoku-extreme/tree/58942f96baeb572ca3127e2a9e9c70f330783d6b"


def bank(split):
    import pyarrow.parquet as pq
    path = DATA / f"bank-{split}.parquet"
    if hashlib.sha256(path.read_bytes()).hexdigest() != BANK[split]:
        raise ValueError("Unexpected Banking77 dataset revision")
    return pq.read_table(path,columns=["text","label"]).to_pylist()


def train(target):
    word = np.ones((77,BINS),dtype=np.float64)
    character = np.zeros_like(word)
    counts = np.ones(77,dtype=np.float64)
    for row in bank("train"):
        text,label = row["text"],row["label"]
        word[label] += features(text)
        values = np.log1p(features(text,character=True))
        character[label] += values / max(float(np.linalg.norm(values)),1)
        counts[label] += 1
    word = np.log(word / word.sum(axis=1,keepdims=True))
    character /= np.maximum(np.linalg.norm(character,axis=1,keepdims=True),1)
    target.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(target,word=word,character=character,prior=np.log(counts / counts.sum()))
    return hashlib.sha256(target.read_bytes()).hexdigest()


def manifest(task, count, seed):
    if task == "intent":
        entries = bank("test")
        rows = random.Random(seed).sample(range(len(entries)),count)
        cases = [{"id":f"bank-{i}","input":entries[i]["text"],"expected":entries[i]["label"],"group":"public-test"} for i in rows]
        return {"id":"banking-intent","title":"Banking77 intent routing","task":task,
                "verifier":"banking77-label-v1","budget_ms":3000,"visibility":"public",
                "source":SRC,"models":["word-nb","character-centroid"],"cases":cases}
    if task == "hanoi":
        return {"id":"hanoi-legal","title":"Tower of Hanoi · legal moves","task":task,
                "verifier":"hanoi-legal-optimal-v1","budget_ms":20000,"visibility":"public",
                "source":"https://mbzuai-oryx.github.io/LoopedWSP/","models":["written-hanoi","classical-hanoi"],
                "cases":[{"id":f"disks-{i}","input":i,"group":"disk-sweep"} for i in range(3, min(count+3,11))]}
    if task == "sudoku":
        path=DATA/"sudoku-extreme-test.csv"
        with path.open("rb") as stream:
            if hashlib.file_digest(stream,"sha256").hexdigest()!="a2fd52aea23d331d5b4ee723c856236e838a9fb9a70e66f4e0e0cf26c338c6a8":
                raise ValueError("Unexpected Sudoku-Extreme test revision")
        with path.open(encoding="utf-8",newline="") as stream:
            pool=list(islice(csv.DictReader(stream),1000))
        rows=random.Random(seed).sample(range(len(pool)),count)
        return {"id":"sudoku-extreme","title":"Sudoku-Extreme · bounded inference","task":task,
                "verifier":"sudoku-constraints-v1","budget_ms":180000,"visibility":"public",
                "source":SUDOKU,"models":["wsp-sudoku","ebr-sudoku"],
                "cases":[{"id":f"sudoku-{i}","input":pool[i]["question"].replace(".","0"),
                          "expected":pool[i]["answer"],"group":"first-thousand-test"} for i in rows]}
    entries = puzzles("test")
    rows = random.Random(seed).sample(range(len(entries)),count)
    return {"id":"maze-checkpoint-matrix","title":"Maze-Hard · checkpoint matrix","task":"maze",
            "verifier":"maze-any-shortest-v1","budget_ms":120000,"visibility":"public",
            "source":"https://huggingface.co/datasets/sapientinc/maze-30x30-hard-1k/tree/549754de3d67eebe57b6b22c7d226b9412d55b07",
            "models":["hrm","wsp","wsp-928","ebr-maze"],"cases":[{"id":f"maze-{i}","input":entries[i]["question"],"group":"public-test"} for i in rows]}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task",choices=["train","maze","intent","hanoi","sudoku"])
    parser.add_argument("--count",type=int,default=12)
    parser.add_argument("--seed",type=int,default=62297)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if args.task=="train":
        if not args.output or args.output.suffix!=".npz":
            parser.error("provide --output for the new .npz model artifact")
        print(train(args.output))
    else:
        if not args.output:
            parser.error("provide an output path")
        atomic_json(args.output,manifest(args.task,args.count,args.seed))
