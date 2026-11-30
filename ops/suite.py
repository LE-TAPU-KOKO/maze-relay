"""Seal, execute, inspect or export a versioned cross-model benchmark."""
import argparse
import asyncio
import json
from pathlib import Path

from harness.eval.contracts import Edition
from harness.eval.registry import Registry
from harness.eval.runner import drain
from harness.eval.storage import Ledger
from .platform import atomic_json


def project(ledger, seal, *, offset=0, limit=20, public=False):
    record = ledger.get(seal)
    if not record:
        raise ValueError("Unknown edition")
    if public and record["edition"]["visibility"] != "public":
        raise ValueError("Private editions cannot be exported")
    cases = record["edition"]["cases"]
    output = {key: val for key, val in record["edition"].items() if key != "cases"}
    rows = ledger.page(seal, limit, offset)
    return {"seal": seal, "counts": ledger.counts(seal), "edition": output,"scores":ledger.scores(seal),
            "models": record["models"], "total": len(cases), "offset": offset,
            "cases": [{k: v for k, v in row.items() if k != "expected"} for row in cases[offset:offset+limit]],
            "receipts": rows}


async def worker(ledger, interval):
    registry=Registry()
    while True:
        for seal in await asyncio.to_thread(ledger.pending):
            try:
                print(json.dumps({"seal":seal,"counts":await drain(ledger,registry,seal)}),flush=True)
            except ValueError as error:
                print(json.dumps({"seal":seal,"rejected":str(error)}),flush=True)
        await asyncio.sleep(interval)


async def execute(ledger,seal,model,lanes):
    registry=Registry()
    await asyncio.gather(*(drain(ledger,registry,seal,model=model) for _ in range(lanes)))
    return {"seal":seal,"counts":ledger.counts(seal)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("seal", "run"):
        cmd = sub.add_parser(action)
        cmd.add_argument("manifest", type=Path)
        cmd.add_argument("--output", type=Path)
    inspect = sub.add_parser("inspect")
    inspect.add_argument("seal")
    inspect.add_argument("--offset", type=int, default=0)
    start = sub.add_parser("execute")
    start.add_argument("seal")
    start.add_argument("--model",required=True)
    start.add_argument("--lanes",type=int,choices=range(1,9),default=1)
    runner=sub.add_parser("worker")
    runner.add_argument("--interval",type=int,default=3)
    args = parser.parse_args()
    ledger = Ledger()
    if args.action == "worker":
        if args.interval < 1:
            parser.error("Polling interval must be positive")
        asyncio.run(worker(ledger,args.interval))
        return
    if args.action == "execute":
        result = asyncio.run(execute(ledger,args.seal,args.model,args.lanes))
    elif args.action == "inspect":
        result = project(ledger,args.seal,offset=args.offset)
    else:
        edition = Edition.model_validate_json(args.manifest.read_bytes())
        registry = Registry()
        _, models = registry.select(edition)
        seal = ledger.seal(edition, models)
        print(seal, flush=True)
        if args.action == "run":
            asyncio.run(drain(ledger,registry,seal))
        result = {"seal": seal, "counts": ledger.counts(seal), "cases": len(edition.cases)}
        if args.output:
            payload = project(ledger,seal,limit=len(edition.cases),public=True)
            atomic_json(args.output,payload,indent=None)
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()
