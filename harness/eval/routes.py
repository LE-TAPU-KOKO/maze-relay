"""Authorized evaluation endpoints. The operator credential stays server-side."""
import asyncio
import json
import re
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from .contracts import Case, Edition, fingerprint
from .external import studio_policy
from .incident import telemetry
from .native import registered, serve_case
from .storage import StudioCapacityError
from harness.tasks import STATE


class Submission(BaseModel):
    study: str
    case: str


def routes(operator, identity, access):
    router = APIRouter(prefix="/api/eval")

    @router.get("/catalog")
    async def catalog(request: Request):
        registry = request.app.eval_registry
        return {"tasks":[task.public() for task in registry.tasks.values()],
                "models":[model.public() for model in registry.models.values()]}

    async def authorize(request):
        if not operator(request):
            who = identity(request)
            flags, _ = await access(who)
            return fingerprint(who), flags
        return None, None

    async def studio_access(request):
        who = identity(request)
        flags, _ = await access(who)
        try:
            return fingerprint(who), studio_policy(flags)
        except ValueError as error:
            raise HTTPException(503, "Studio policy is unavailable") from error

    @router.get("/control")
    async def control(request: Request):
        from datetime import UTC, datetime
        path=STATE/"control-projection.json"
        if not path.exists():
            raise HTTPException(404,"Native control projection is unavailable")
        report=json.loads(path.read_text(encoding="utf-8"))
        if not operator(request):
            report={key:report[key] for key in ("source","captured_at","warehouse","studies","guardrails") if key in report}
        report["relay_checked_at"]=datetime.now(UTC).isoformat()
        report["runtime"]={"boot":request.app.boot,"pending_delivery_error":bool(request.app.outbox_error)}
        return report

    @router.get("/incident-telemetry")
    async def incident_telemetry(request: Request, study: list[str] = Query()):
        if not operator(request):
            raise HTTPException(403,"Operator authentication required")
        specs = registered()
        if len(study)!=2 or len(set(study))!=2 or any(key not in specs for key in study):
            raise HTTPException(422,"Supply two distinct registered studies")
        scopes = {key:specs[key]["native_id"] for key in study}
        def read():
            with request.app.ledger.db() as db:
                return telemetry(db,request.app.boot,scopes)
        return await asyncio.to_thread(read)

    @router.get("/editions")
    async def editions(request: Request):
        owner, _ = await authorize(request)
        return await asyncio.to_thread(request.app.eval_store.list, participant=owner)

    @router.get("/studio")
    async def studio_status(request: Request):
        _, policy = await studio_access(request)
        return {"enabled": policy is not None, "limits": policy.model_dump() if policy else None}

    @router.post("/studio", status_code=201)
    async def studio_submit(body: Edition, request: Request):
        owner, policy = await studio_access(request)
        if policy is None:
            raise HTTPException(409, "Flagsmith has closed Studio submissions")
        registry = request.app.eval_registry
        try:
            policy.check(body, [registry.models[key] for key in body.models])
            _, models = await asyncio.to_thread(registry.select, body)
            store = request.app.eval_store
            result = await asyncio.to_thread(store.seal, body, models, owner=owner, limits=policy)
        except StudioCapacityError as error:
            raise HTTPException(429, str(error), headers={"Retry-After": "5"}) from error
        except (KeyError, ValueError) as error:
            detail = str(error) if isinstance(error, ValueError) else "A model is outside the Studio catalog"
            raise HTTPException(422, detail) from error
        return {"seal": result, "counts": await asyncio.to_thread(store.counts, result)}

    @router.post("/editions", status_code=201)
    async def seal(body: Edition, request: Request):
        if not operator(request):
            raise HTTPException(403,"Operator authentication required")
        try:
            _, models = request.app.eval_registry.select(body)
            result = await asyncio.to_thread(request.app.eval_store.seal,body,models)
        except ValueError as error:
            raise HTTPException(422,str(error)) from error
        return {"seal":result}

    @router.get("/editions/{seal}/cases")
    async def cases(seal: str, request: Request, offset: int = 0):
        owner, _ = await authorize(request)
        if not re.fullmatch(r"[a-f0-9]{64}",seal) or offset < 0:
            raise HTTPException(404,"Edition unavailable")
        store = request.app.eval_store
        record = await asyncio.to_thread(store.get,seal)
        can_read = record and (record["edition"]["visibility"] == "public" or owner is None
                               or await asyncio.to_thread(store.owned, seal, owner))
        if not can_read:
            raise HTTPException(404,"Edition unavailable")
        from ops.suite import project
        return await asyncio.to_thread(project,store,seal,offset=offset)

    @router.post("/serve")
    async def serve(body: Submission, request: Request):
        if not operator(request):
            raise HTTPException(403,"Operator authentication required")
        spec = registered().get(body.study)
        if not spec:
            raise HTTPException(404,"Study unavailable")
        record = await asyncio.to_thread(request.app.eval_store.get,spec["seal"])
        if not record:
            raise HTTPException(409,"Study edition is unavailable")
        case = next((item for item in record["edition"]["cases"] if item["id"] == body.case),None)
        if case is None:
            raise HTTPException(404,"Case is outside the sealed study")
        return await serve_case(request.app,body.study,spec,Case.model_validate(case))

    return router
