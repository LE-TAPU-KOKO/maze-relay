"""Authorized evaluation endpoints. The operator credential stays server-side."""
import asyncio
import json
import re
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from .contracts import Case, Edition
from .native import registered, serve_case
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
            await access(who)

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

    @router.get("/editions")
    async def editions(request: Request):
        await authorize(request)
        records=await asyncio.to_thread(request.app.eval_store.list)
        return records if operator(request) else [row for row in records if row["visibility"]=="public"]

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
        await authorize(request)
        if not re.fullmatch(r"[a-f0-9]{64}",seal) or offset < 0:
            raise HTTPException(404,"Edition unavailable")
        store = request.app.eval_store
        record = await asyncio.to_thread(store.get,seal)
        if not record or (record["edition"]["visibility"] != "public" and not operator(request)):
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
