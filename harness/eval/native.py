"""Serve approved non-maze study fixtures through native Flagsmith assignment."""
import asyncio
import json
import time
import uuid

from fastapi import HTTPException

from harness.tasks import STATE
from .contracts import Case
from .runner import evaluate

STUDIES = STATE / "eval-native.json"


def registered():
    return json.loads(STUDIES.read_text(encoding="utf-8")) if STUDIES.exists() else {}


def study_id(key, case):
    return "eval-" + key + "-" + case


def run_id(key, case):
    return str(uuid.uuid5(uuid.NAMESPACE_URL,"maze-relay/evaluation/"+study_id(key,case)))


async def serve_case(app, key, spec, case):
    identity = study_id(key,case.id)
    request = run_id(key,case.id)
    lock = app.eval_lock
    async with lock:
        with app.ledger.db() as db:
            old = db.execute("SELECT receipt FROM runs WHERE id=?",(request,)).fetchone()
        if old:
            return json.loads(old[0])
        if app.outbox_error:
            raise HTTPException(503,"Measurement is degraded")
        traits = {"member":"yes","eval_study":key,"task":spec["task"]}
        try:
            flags, global_flags = await asyncio.gather(
                asyncio.to_thread(app.sdk.get_identity_flags,identity,traits),
                asyncio.to_thread(app.sdk.get_environment_flags),
            )
            preview = flags.get_flag(spec["flag"])
            if (global_flags.is_feature_enabled("solver_emergency_stop")
                    or flags.is_feature_enabled("eval_safe_route")):
                raise HTTPException(409,"Protected cohort is fenced before exposure")
            if not preview.enabled or not preview.experiment or not preview.experiment.in_experiment:
                raise HTTPException(409,"This fixture is outside the active experiment")
        except HTTPException:
            raise
        except Exception as error:
            raise HTTPException(503,"Flagsmith is unavailable") from error
        if not app.ledger.first(str(spec["native_id"]),identity,request):
            raise HTTPException(409,"This exposure requires reconciliation")
        try:
            flag = await asyncio.to_thread(app.sdk.get_experiment_flag,spec["flag"],identity,traits)
        except Exception as error:
            raise HTTPException(503,"Exposure acknowledgement was unavailable. Reconcile before retrying.") from error
        revision = spec["models"].get(flag.value)
        if (not flag.enabled or not flag.variant or not flag.experiment
                or not flag.experiment.in_experiment or flag.experiment.id != spec["native_id"]
                or revision is None or revision != app.eval_registry.models[flag.value].public()):
            raise HTTPException(409,"Native assignment differs from the registered model revision")
        model = app.eval_registry.models[flag.value]
        if not model.release_eligible:
            raise HTTPException(409,"Model is ineligible for serving")
        task = app.eval_registry.tasks[spec["task"]]
        result = await evaluate(task,case,model,app.eval_workers[model.id],spec["budget_ms"])
        served = model.id if result["verified"] else "rescue"
        if served == "rescue":
            result["fallback"] = {"route":"manual-review"}
        receipt = {**result,"id":request,"identity":identity,"mode":"serve","phase":key,"intent":"study",
                   "traffic":"clean","task":task.id,"source":"simulated","experiment":spec["native_id"],
                   "enrolled":True,"converted":result["verified"],"status":"complete","boot":app.boot,
                   "variant":flag.variant,"assigned":model.id,"served":served,
                   "created":time.time(),"ms":result["duration_ms"]}
        app.ledger.begin(receipt, spec["seal"])
        app.ledger.save(receipt,final=True)
        return receipt
