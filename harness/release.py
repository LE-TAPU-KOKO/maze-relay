"""Reusable Flagsmith decision and verified inference path for an application task."""
import asyncio
import time
from dataclasses import dataclass
from typing import Callable

@dataclass(frozen=True)
class Task:
    # The proof is computed by the application and is never sent to the worker.
    verify: Callable
    fallback: Callable

async def serve(*, sdk, flags, feature, identity, traits, allow_enrollment, claim,
                workers, task, payload, proof, deadline, receipt, persist):
    try:
        flag=flags.get_flag(feature)
    except Exception:
        receipt.update(status="complete",served="rescue",reason="route_unavailable",path=task.fallback(payload,proof))
        return
    exp=getattr(flag,"experiment",None)
    if allow_enrollment and exp and exp.in_experiment and claim(str(exp.id),identity,receipt["id"]):
        try:
            flag=await asyncio.to_thread(sdk.get_experiment_flag,feature,identity,traits)
        except Exception:
            receipt.update(status="complete",served="rescue",reason="assignment_unavailable",
                           path=task.fallback(payload,proof))
            return
        if flag.experiment and flag.experiment.in_experiment and flag.variant:
            receipt.update(enrolled=True,experiment=flag.experiment.id)
    key=flag.value
    receipt.update(assigned=key,variant=getattr(flag,"variant",None) or "default")
    persist(receipt)
    if flag.enabled and key in workers:
        result=await workers[key].infer(payload,deadline)
    else:
        result={"error":"unknown_or_disabled_route"}
    output,reason=task.verify(payload,result.get("prediction",""),proof)
    timely=time.monotonic()<=deadline
    accepted=bool(output) and timely and "error" not in result
    receipt.update(status="complete",served=key if accepted else "rescue",
                   path=output if accepted else task.fallback(payload,proof),
                   reason=result.get("error",reason if timely else "inference_deadline"),
                   iterations=result.get("iterations",0),model_ms=result.get("model_ms"),
                   converted=bool(receipt["enrolled"] and accepted))

