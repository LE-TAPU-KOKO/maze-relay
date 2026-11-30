"""Evaluate each compatible model against the same independently scored cases."""
import asyncio
import time

from harness.runtime import Worker
from .contracts import Edition


async def evaluate(task, case, model, worker, budget_ms):
    value, reference = task.prepare(case.input, case.expected)
    start = time.monotonic()
    started_ns = time.perf_counter_ns()
    result = await worker.infer(value, start + budget_ms / 1000)
    elapsed = (time.perf_counter_ns() - started_ns) / 1_000_000
    error = result.get("error")
    if error or elapsed > budget_ms:
        reason = str(error).replace("_", "-") if error else "inference-deadline"
        verdict = {"verified": False, "reason": reason, "output": None}
    else:
        scored = task.verify(value, result.get("prediction"), reference)
        verdict = scored.model_dump(exclude={"checks"} if scored.checks is None else set())
    return {"case": case.id, "group": case.group, "model": model.id, "revision": model.revision,
            "verifier": task.revision, "budget_ms": budget_ms,
            "duration_ms": round(elapsed, 2), "model_ms": result.get("model_ms"),
            "iterations": result.get("iterations"), **verdict}


async def drain(ledger, registry, seal, *, model=None):
    sealed = ledger.get(seal)
    if not sealed:
        raise ValueError("Unknown edition seal")
    edition = Edition.model_validate(sealed["edition"])
    task, models = registry.select(edition)
    if sealed["models"] != {model.id: model.public() for model in models}:
        raise ValueError("Model registry differs from the sealed revision")
    if model is not None:
        models = [entry for entry in models if entry.id == model]
        if not models:
            raise ValueError("Model is outside the sealed roster")
    workers = {model.id: Worker(model.id, model.model_dump()) for model in models}
    nodes = {model.id: model for model in models}
    try:
        while owned := await asyncio.to_thread(ledger.claim, seal, 30 + edition.budget_ms / 1000,model):
            ordinal, key, lease = owned
            outcome = await evaluate(task, edition.cases[ordinal], nodes[key], workers[key], edition.budget_ms)
            await asyncio.to_thread(ledger.finish, seal, ordinal, key, lease, outcome)
    finally:
        await asyncio.gather(*(worker.stop() for worker in workers.values()))
    return ledger.counts(seal)
