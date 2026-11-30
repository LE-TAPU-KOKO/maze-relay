"""Prepare and score a sealed Maze-Hard comparison against both path definitions."""
import argparse
from hashlib import file_digest
import random
from pathlib import Path

from harness.tasks import ARTIFACTS, puzzles
from harness.eval.storage import Ledger
from .platform import atomic_json


SOURCE = "https://huggingface.co/datasets/sapientinc/maze-30x30-hard-1k/tree/549754de3d67eebe57b6b22c7d226b9412d55b07"
TEST_DIGEST = "5120d52088fb3f8036e62e90103808a79ba58847d8601f9451f40991b0903a62"


def manifest(edition, count, seed, models, budget):
    with (ARTIFACTS/"maze-30x30/test.csv").open("rb") as stream:
        if file_digest(stream,"sha256").hexdigest() != TEST_DIGEST:
            raise ValueError("The Maze-Hard test split differs from its pinned revision")
    data = puzzles("test")
    if not 1 <= count <= len(data):
        raise ValueError("Sample count must fit the pinned test split")
    indexes = sorted(random.Random(seed).sample(range(len(data)),count))
    return {"id":edition,"title":"Maze-Hard · fixed compute comparison","task":"maze",
            "verifier":"maze-any-shortest-v1","budget_ms":budget,"visibility":"public","source":SOURCE,
            "models":models,"cases":[
                {"id":f"maze-{index}","input":data[index]["question"],"expected":data[index]["answer"],"group":"paper-test"}
                for index in indexes]}


def report(ledger, seal):
    record = ledger.get(seal)
    if not record or record["edition"]["task"] != "maze":
        raise ValueError("Supply a sealed Maze-Hard edition")
    edition = record["edition"]
    count = len(edition["cases"])
    if not all(case.get("expected") is not None for case in edition["cases"]):
        raise ValueError("Canonical labels must be in the sealed edition")
    if ledger.counts(seal) != {"complete":count*len(edition["models"])}:
        raise ValueError("The sealed horizon has not finished")
    scores = ledger.scores(seal)
    return {"seal":seal,"cases":count,"budget_ms":edition["budget_ms"],"source":edition["source"],
            "models":{name:{"revision":record["models"][name]["revision"],"canonical_exact":0,**values}
                      for name,values in scores.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command",required=True)
    prepare = sub.add_parser("prepare")
    prepare.add_argument("--edition",default="maze-fixed-compute")
    prepare.add_argument("--count",type=int,default=50)
    prepare.add_argument("--seed",type=int,default=62297)
    prepare.add_argument("--budget-ms",type=int,default=30000)
    prepare.add_argument("--models",nargs="+",required=True)
    prepare.add_argument("--output",type=Path,required=True)
    export = sub.add_parser("report")
    export.add_argument("seal")
    export.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        data = manifest(args.edition,args.count,args.seed,args.models,args.budget_ms)
        print(f"Prepared {len(data['cases'])} held-out mazes")
    else:
        data = report(Ledger(),args.seal)
        print(f"Scored {data['cases']} held-out mazes")
    atomic_json(args.output,data)


if __name__ == "__main__":
    main()
