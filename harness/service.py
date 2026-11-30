import asyncio
import hashlib
import hmac
import json
import math
import os
import re
import secrets
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from flagsmith import EventProcessorConfig, Flagsmith
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from .tasks import ROOT, STATE, grid_id, normalize, puzzles, shortest, verify
from .runtime import Worker, settings
from .store import Ledger, participant_scope
from .release import Task, serve
from .evaluation import pick_winner
from .policy import guard_reason
from .studies import STUDIES, LEGACY, generated_maze, enrolled_cases
from .arrival_clock import PHASE as PACED_PHASE, status as arrival_summary, path as arrival_path, connection as arrival_db
from .arena import arena_policy, DEFAULT_MODELS

from .eval.registry import Registry as EvalRegistry
from .eval.storage import Ledger as EvalLedger
from .eval.routes import routes as eval_routes

MAZE=Task(verify=verify,fallback=lambda grid, optimum: optimum)


async def deliver_outbox(app):
    async with httpx.AsyncClient(timeout=5,trust_env=False) as client:
        while True:
            with app.ledger.db() as c:
                batch=c.execute("SELECT rowid,payload FROM outbox WHERE sent=0 ORDER BY rowid LIMIT 100").fetchall()
            if batch:
                try:
                    response=await client.post(app.cfg["url"]+"/api/v1/events/",headers={"X-Environment-Key":app.cfg["key"]},
                                               json={"events":[json.loads(r[1]) for r in batch]})
                    response.raise_for_status()
                    ack=response.json()
                    if not isinstance(ack,dict) or ack.get("rejected") or ("accepted" in ack and ack["accepted"]!=len(batch)):
                        app.outbox_error="ingestion_rejected"
                        await asyncio.sleep(5)
                        continue
                    with app.ledger.db() as c:
                        c.executemany("UPDATE outbox SET sent=1 WHERE rowid=?",[(r[0],) for r in batch])
                    app.outbox_error=None
                except (httpx.HTTPError,ValueError) as e:
                    app.outbox_error=type(e).__name__
            await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(app):
    app.cfg=settings()
    app.ledger=Ledger()
    app.eval_registry=EvalRegistry()
    app.eval_store=EvalLedger()
    app.eval_lock=asyncio.Lock()
    app.eval_workers={key:Worker(key,model.model_dump()) for key,model in app.eval_registry.models.items() if model.release_eligible}
    app.sdk=Flagsmith(environment_key=app.cfg["key"],api_url=app.cfg["url"]+"/api/v1/",
                      request_timeout_seconds=3,enable_events=True,
                      event_processor_config=EventProcessorConfig(events_api_url=app.cfg["url"]+"/api/",flush_interval_seconds=1))
    app.specs=json.loads(Path(os.getenv("ADAPTER_REGISTRY",ROOT/"adapters.json")).read_text(encoding="utf-8"))
    app.workers={key:Worker(key,spec) for key,spec in app.specs.items()}
    app.shadow={key:Worker(key,spec) for key,spec in app.specs.items()}
    app.jobs=set()
    app.active=set()
    app.arena_busy=False
    app.boot=uuid.uuid4().hex[:12]
    app.outbox_error=None
    app.limit=float(os.getenv("SOLVE_DEADLINE","20"))
    await asyncio.gather(*(w.start() for w in app.workers.values()))
    if os.getenv("HRM_DEVICE")=="cuda" and "hrm" in app.workers:
        warm=await app.workers["hrm"].infer(puzzles("train")[0]["question"],time.monotonic()+60)
        if warm.get("error"):raise RuntimeError("HRM inference warmup failed")
    delivery=asyncio.create_task(deliver_outbox(app))
    try: yield
    finally:
        delivery.cancel()
        for t in list(app.jobs): t.cancel()
        await asyncio.gather(delivery,*app.jobs,return_exceptions=True)
        await asyncio.gather(*(w.stop() for w in [*app.workers.values(),*app.shadow.values(),*app.eval_workers.values()]))
        app.sdk.close()


app=FastAPI(title="Maze Relay",lifespan=lifespan,docs_url="/api/docs")


@app.middleware("http")
async def ingress(request,call_next):
    request.state.started=time.monotonic()
    if request.method=="POST":
        origin=request.headers.get("origin")
        public_origin=os.getenv("RELAY_PUBLIC_ORIGIN")
        if origin and (origin != public_origin if public_origin else origin.split("://",1)[-1] != request.headers.get("host")):
            return JSONResponse({"detail":"Origin mismatch"},403)
        # Accept only bounded, non-chunked request bodies at the public edge.
        length=request.headers.get("content-length","")
        if not length.isdigit() or int(length)>16000:
            return JSONResponse({"detail":"Payload must fit in 16 KB"},413)
    response = await call_next(request)
    if request.url.path.startswith(("/api/eval/editions", "/api/eval/studio")):
        response.headers["Cache-Control"] = "private, no-store"
    return response


def signed(text):
    return hmac.digest(app.cfg["session"].encode(),text.encode(),"sha256").hex()


def is_operator(request):
    return hmac.compare_digest(request.headers.get("authorization",""),"Bearer "+app.cfg["sim_token"])


def identity(request,sim=None):
    if sim and is_operator(request): return "sim-"+sim
    value=request.cookies.get("maze_session","")
    raw,_,sig=value.partition(".")
    if len(raw)!=24 or not hmac.compare_digest(signed(raw),sig):
        raise HTTPException(401,"Join the local event to run a model")
    return "pilot-"+raw


async def access(who,traffic=None,sla_ms=None,study=None):
    traits={"member":"yes"}
    if traffic is not None:traits["traffic"]=traffic
    if sla_ms is not None:traits["sla_ms"]=sla_ms
    if study is not None:traits["study"]=study
    try:
        flags=await asyncio.to_thread(app.sdk.get_identity_flags,who,traits)
        if not flags.is_feature_enabled("race_access"): raise HTTPException(403,"Participant segment is disabled")
        return flags,traits
    except HTTPException: raise
    except Exception as exc: raise HTTPException(503,"Flagsmith is unavailable") from exc


async def resolve_policy(who, traffic, sla_ms, deadline, *, weighted=False, size=30,study=None):
    try:
        async with asyncio.timeout(max(0,deadline-time.monotonic())):
            identity_result,global_flags=await asyncio.gather(
                access(who,traffic,sla_ms,study),asyncio.to_thread(app.sdk.get_environment_flags),
                return_exceptions=True)
        if isinstance(identity_result,Exception):
            raise identity_result
        if isinstance(global_flags,Exception):
            raise global_flags
        flags,traits=identity_result
        stop=global_flags.is_feature_enabled("solver_emergency_stop")
        safe=flags.is_feature_enabled("solver_safe_mode")
        return flags,traits,guard_reason(stop,safe,weighted,size)
    except TimeoutError:
        return None,None,"policy_lookup_deadline"
    except HTTPException as exc:
        if exc.status_code!=503:
            raise
    except Exception:
        pass
    return None,None,"platform_unavailable"


class Join(BaseModel):
    invite: str=Field(default="",max_length=180)


@app.post("/api/join")
async def join(request:Request, data:Join):
    invite=os.getenv("EVENT_INVITE")
    if invite:
        if not hmac.compare_digest(data.invite,invite): raise HTTPException(403,"Invalid event invitation")
    elif os.getenv("LOCAL_EVENT","1")!="1" or request.url.hostname not in {"localhost","127.0.0.1","::1","testserver"}:
        raise HTTPException(403,"A private invitation is required")
    try: who=identity(request);raw=who.removeprefix("pilot-")
    except HTTPException: raw=secrets.token_hex(12);who="pilot-"+raw
    await access(who)
    response=JSONResponse({"identity":who,"member":True})
    secure = bool(os.getenv("RELAY_PUBLIC_ORIGIN")) or request.url.scheme == "https"
    response.set_cookie("maze_session",raw+"."+signed(raw),httponly=True,samesite="strict",max_age=86400,secure=secure)
    return response


@app.get("/runtime.json")
def runtime_config(request:Request):
    try:
        identity(request)
        session_present=True
    except HTTPException:
        session_present=False
    return JSONResponse({"execution":"relay","session_present":session_present,
                         "control_console":os.getenv("CONTROL_CONSOLE_URL") or None,
                         "flagsmith_dashboard":os.getenv("DASHBOARD_URL") or None},
                        headers={"Cache-Control":"private, no-store"})


@app.get("/api/health")
def health():
    return {"ready":True,"boot":app.boot,"outbox_error":app.outbox_error,"deadline_s":app.limit,
            "dashboard_url":os.getenv("DASHBOARD_URL","http://localhost:8000"),
            "adapters":{key:{k:spec[k] for k in ("label","sha256","inference") if k in spec} for key,spec in app.specs.items()}}


@app.get("/api/operator/telemetry")
def operator_telemetry(request:Request):
    if not is_operator(request):
        raise HTTPException(403,"Operator authentication required")
    return {"boot":app.boot,"inflight":len(app.active),"outbox_error":app.outbox_error,
            **app.ledger.telemetry(app.boot)}


@app.get("/api/operator/arrival-status")
async def arrival_status(request:Request):
    if not is_operator(request):
        raise HTTPException(403,"Operator authentication required")
    try:
        flags=await asyncio.to_thread(app.sdk.get_environment_flags)
        enabled=(flags.is_feature_enabled("synthetic_arrivals")
                 and not flags.is_feature_enabled("solver_emergency_stop"))
    except Exception:
        enabled=False
    return {"enabled":enabled,"source":"simulated","boot":app.boot}


@app.get("/api/research/arrivals")
def arrivals():
    return arrival_summary()


@app.get("/api/operator/arrival-receipt/{run_id}")
def arrival_receipt(request:Request,run_id:uuid.UUID):
    if not is_operator(request):
        raise HTTPException(403,"Operator authentication required")
    with app.ledger.db() as db:
        row=db.execute("SELECT receipt FROM runs WHERE id=? AND json_extract(receipt,'$.phase')=?",
                       (str(run_id),PACED_PHASE)).fetchone()
    if not row:
        raise HTTPException(404,"Arrival receipt not found")
    record=json.loads(row[0])
    return JSONResponse(record,status_code=202 if record["status"]=="running" else 200)


def check_arrival(job):
    expected=uuid.uuid5(uuid.NAMESPACE_URL,"maze-release/"+job.simulated_user)
    if job.request_id!=expected or not arrival_path().exists():
        raise HTTPException(422,"A scheduled arrival must use its stable request ID")
    position=int(job.simulated_user.rsplit("-",1)[1])
    with arrival_db(read_only=True) as db:
        row=db.execute("SELECT due,closes,state FROM windows WHERE position=?", (position,)).fetchone()
    if not row or row["state"]!="sending" or not row["due"]<=time.time()<row["closes"]:
        raise HTTPException(422,"The simulated arrival window is closed")


@app.get("/api/operator/routing")
async def explain_routing(request:Request,traffic:Literal["clean","shifted"]="clean",sla_ms:int=20000,phase:Literal[tuple(STUDIES)]="ab"):
    if not is_operator(request):
        raise HTTPException(403,"Operator authentication required")
    if not 100<=sla_ms<=120000:
        raise HTTPException(422,"SLA must be 100–120000 milliseconds")
    who=f"ops-policy-{phase}-{traffic}-{sla_ms}"
    flags,traits,reason=await resolve_policy(who,traffic,sla_ms,time.monotonic()+3,study=None if phase in LEGACY else phase)
    return route_preview(flags,traits,reason,phase,traffic,sla_ms)


def route_preview(flags,traits,reason,phase,traffic,sla_ms):
    if reason:
        return {"boot":app.boot,"route":"rescue","reason":reason,"traffic":traffic,"sla_ms":sla_ms}
    try:
        flag=flags.get_flag(STUDIES[phase].flag)
        route=flag.value if flag.enabled and flag.value in app.workers else None
        variant=getattr(flag,"variant",None)
    except Exception:
        route,variant=None,None
    return {"boot":app.boot,"route":route or "rescue","variant":variant,
            "reason":"flagsmith_route" if route else "unknown_or_disabled_route",
            "traffic":traits["traffic"],"sla_ms":traits["sla_ms"]}


@app.get("/api/runtime/policy")
async def runtime_policy(request:Request):
    """Compare allowlisted traits using passive SDK reads on stable probe identities."""
    who=identity(request)
    deadline=time.monotonic()+3
    profiles=(("standard","clean",20000),("strict","clean",1499),("shifted","shifted",20000))
    resolved=await asyncio.gather(*(resolve_policy(f"{who}-preview-{key}",traffic,sla,deadline)
                                   for key,traffic,sla in profiles))
    lanes={key:route_preview(*decision,"ab",traffic,sla) for (key,traffic,sla),decision in zip(profiles,resolved)}
    flags,_,blocked=resolved[0]
    arena=arena_policy(flags,app.shadow) if not blocked else None
    return JSONResponse({"boot":app.boot,"checked_at":time.time(),"flag":STUDIES["ab"].flag,
                         "profiles":lanes,"arena":arena},headers={"Cache-Control":"private, no-store"})


@app.get("/api/evaluation")
async def evaluation_report(request:Request):
    who=identity(request)
    await access(who)
    path=STATE/"evaluation"/"latest.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"status":"empty"}


@app.get("/api/benchmarks")
async def benchmark_editions(request:Request):
    who=identity(request)
    await access(who)
    directory=STATE/"evaluation"/"editions"
    paths=sorted(directory.glob("*.json"),key=lambda path:path.stat().st_mtime,reverse=True)[:16]
    return [json.loads(path.read_text(encoding="utf-8")) for path in paths]


@app.get("/api/benchmarks/{seal}/cases")
async def benchmark_cases(request:Request,seal:str,page:int=0):
    who=identity(request)
    await access(who)
    if not re.fullmatch(r"[0-9a-f]{64}",seal) or page<0:
        raise HTTPException(404,"Benchmark edition not found")
    path=STATE/"evaluation"/"reports"/(seal+".json")
    if not path.exists():
        raise HTTPException(404,"Benchmark receipts are unavailable")
    from ops.replays import paired_receipts
    report=json.loads(path.read_text(encoding="utf-8"))
    count=len(report["receipts"])
    page_report={**report,"receipts":report["receipts"][page*32:(page+1)*32]}
    with app.ledger.db() as db:
        records=list(paired_receipts(db,page_report))
    return {"count":count,"records":records}


@app.get("/api/arena/rules")
async def rules(request:Request):
    who=identity(request)
    flags,_,bypass=await resolve_policy(who,"clean",20000,time.monotonic()+3)
    policy=arena_policy(flags,app.shadow) if not bypass else None
    if policy is None:
        return {"enabled":False,"reason":bypass or "arena_disabled"}
    return {"enabled":True,"budget_ms":policy["budget_ms"],
            "models":[{"id":k,"label":app.specs[k]["label"]} for k in policy["models"]]}


@app.get("/api/arena/board")
async def arena_board(request:Request,seed:int,profile:Literal["short","long"]="long"):
    who=identity(request)
    flags,_,bypass=await resolve_policy(who,"clean",20000,time.monotonic()+3)
    if bypass or arena_policy(flags,app.shadow) is None:
        raise HTTPException(403,"Arena is disabled in Flagsmith")
    if not 0<=seed<2**31:
        raise HTTPException(422,"Seed must fit in a signed 32-bit integer")
    grid=generated_maze(seed,profile=="long")
    return {"grid":grid,"seed":seed,"profile":profile,"puzzle":grid_id(grid)}


@app.get("/api/research/{study}")
def research_report(study:str):
    if study not in STUDIES or study in LEGACY:
        raise HTTPException(404,"Unknown research study")
    path=STATE/"research"/(study+".json")
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"status":"awaiting_report"}


@app.get("/api/puzzle/{index}")
def sample(index:int):
    row=puzzles("train")[index%len(puzzles("train"))]
    return {"grid":row["question"],"split":"train","index":index%len(puzzles("train")),"size":30}


@app.get("/api/session")
async def session(request:Request):
    who=identity(request)
    await access(who)
    return {"identity":who,"member":True}


class Job(BaseModel):
    grid:str=Field(min_length=9,max_length=1800)
    request_id:uuid.UUID
    mode:Literal["serve","shadow","arena"]="serve"
    phase:Literal[tuple(STUDIES)]="ab"
    simulated_user:str|None=Field(default=None,pattern=r"^[a-zA-Z0-9_-]{1,80}$")
    traffic:Literal["clean","shifted"]="clean"
    sla_ms:int|None=Field(default=None,ge=100,le=120000)
    intent:Literal["study","evaluate"]="study"
    arena_budget_ms:int|None=Field(default=None,ge=200,le=90000)
    arena_models:tuple[str,str]|None=None


@app.post("/api/solve")
@app.post("/solve",include_in_schema=False)
async def solve(request:Request,job:Job):
    who=identity(request,job.simulated_user)
    operator=is_operator(request)
    if (job.phase!="ab" or job.intent=="evaluate") and not operator:
        raise HTTPException(403,"Calibration and evaluation intents are operator-only")
    if job.arena_budget_ms is not None and (job.intent!="evaluate" or job.mode!="arena"):
        raise HTTPException(422,"Arena budgets apply to operator evaluation matches")
    if job.arena_models is not None and job.mode!="arena":
        raise HTTPException(422,"Choose models only for an arena match")
    if job.phase not in LEGACY and (job.mode!="serve" or job.intent!="study" or job.simulated_user is None):
        raise HTTPException(422,"Research uses scheduled operator scoring requests")
    try: grid=normalize(job.grid)
    except ValueError as e: raise HTTPException(422,str(e)) from e
    research=job.phase if job.phase not in LEGACY else None
    if research:
        cases=await asyncio.to_thread(enrolled_cases,research)
        enrolled_input=cases.get(job.simulated_user)
        expected_traffic="shifted" if research=="wall-shift" else "clean"
        if enrolled_input!=grid_id(grid) or job.traffic!=expected_traffic or job.sla_ms is not None:
            raise HTTPException(422,"Request does not match the sealed research workload")
    if research==PACED_PHASE:
        check_arrival(job)
    optimum=shortest(grid)
    if not optimum: raise HTTPException(422,"Goal is unreachable")
    size=math.isqrt(len(grid))
    weighted=any(c.isdigit() for c in grid)
    open_fraction=(len(grid)-grid.count("#"))/len(grid)
    traffic=("shifted" if weighted or size!=30 or open_fraction<.10 or open_fraction>.85 or (job.traffic=="shifted" and operator) else "clean")
    start=request.state.started
    budget=min(app.limit,job.sla_ms/1000) if job.sla_ms is not None else app.limit
    sla_ms=job.sla_ms if job.sla_ms is not None else int(app.limit*1000)
    deadline=start+budget
    if budget<1.5:deadline-=min(.08,budget*.1)
    flags,traits,bypass=await resolve_policy(who,traffic,sla_ms,deadline,weighted=weighted,size=size,study=research)
    if flags is None and job.mode!="serve":
        raise HTTPException(503,bypass)
    run=str(job.request_id)
    with app.ledger.db() as c:
        cached=c.execute("SELECT who,fingerprint,receipt FROM runs WHERE id=?",(run,)).fetchone()
    finger=hashlib.sha256(json.dumps([grid,job.mode,job.phase,traffic]+([job.sla_ms] if job.sla_ms is not None else [])+([job.intent,job.arena_budget_ms] if job.intent!="study" else [])+([job.arena_models] if job.arena_models else [])).encode()).hexdigest()
    if cached:
        if (who,finger)!=cached[:2]: raise HTTPException(409,"Request ID already used")
        previous=json.loads(cached[2])
        if previous["status"]=="rejected":
            raise HTTPException(previous.get("http_status",409),previous["reason"])
        if previous["status"]=="failed":
            raise HTTPException(500,previous["reason"])
        return JSONResponse(previous,status_code=202 if previous["status"]=="running" else 200,
                            background=BackgroundTask(app.ledger.delivered,previous) if previous["status"]=="complete" else None)
    if who in app.active or len(app.active)>=int(os.getenv("MAX_INFLIGHT","8")):
        raise HTTPException(429,"Inference capacity reached",headers={"Retry-After":"1"})
    pair=None
    arena_budget=None
    if job.mode=="arena" and bypass is None:
        policy=arena_policy(flags,app.shadow)
        if policy is None:
            raise HTTPException(403,"Arena is disabled in Flagsmith")
        pair=job.arena_models or DEFAULT_MODELS
        if pair[0]==pair[1] or any(k not in policy["models"] for k in pair):
            raise HTTPException(422,"Pick two different models allowed by Flagsmith")
        if app.arena_busy or any(app.shadow[key].lock.locked() for key in pair):
            raise HTTPException(429,"Arena workers are busy",headers={"Retry-After":"1"})
        arena_budget=(job.arena_budget_ms or policy["budget_ms"])/1000
    r={"id":run,"identity":who,"grid":grid,"puzzle":grid_id(grid),"size":size,"mode":job.mode,
       "phase":job.phase,"intent":job.intent,"traffic":traffic,"traits":{"member":"yes","traffic":traffic,"sla_ms":sla_ms},"budget_ms":round(budget*1000),
       "status":"running","created":time.time(),"boot":app.boot,"variant":None,"assigned":None,"served":None,
       "experiment":None,"enrolled":False,"converted":False,"iterations":0,"path":[],"reason":None}
    if research:
        r["traits"]["study"]=research
        r["source"]="simulated"
    app.active.add(who)
    if job.mode=="arena":app.arena_busy=True
    try:
        app.ledger.begin(r,finger)
        flag_name=STUDIES[job.phase].flag
        if bypass:
            if job.mode=="arena":raise HTTPException(409,bypass)
            r.update(status="complete",served="rescue",reason=bypass,path=optimum)
        elif job.mode=="arena":
            app.ledger.save(r)
            finish=time.monotonic()+arena_budget
            async def race(key,worker):
                result=await worker.infer(grid,finish)
                path,reason=verify(grid,result.get("prediction",""),optimum)
                return {"model":key,"path":path,"reason":result.get("error",reason),
                        "iterations":result.get("iterations",0),"model_ms":result.get("model_ms")}
            outcomes=await asyncio.gather(*(race(k,app.shadow[k]) for k in pair))
            winner,winner_reason=pick_winner(outcomes)
            r.update(status="complete",arena=outcomes,reason="arena_complete",
                     winner=winner,winner_reason=winner_reason,arena_budget_ms=round(arena_budget*1000))
        else:
            scored=job.intent=="study" and (operator or os.getenv("SCORED_TRAFFIC","participants")=="participants")
            await serve(sdk=app.sdk,flags=flags,feature=flag_name,identity=who,traits=traits,allow_enrollment=scored,
                        claim=app.ledger.first,workers=app.workers,task=MAZE,payload=grid,proof=optimum,
                        deadline=deadline,receipt=r,persist=app.ledger.save)
        r["ms"]=round((time.monotonic()-start)*1000,2)
        if await request.is_disconnected():
            r.update(converted=False,reason="client_disconnected")
        app.ledger.save(r,final=True)
        if job.mode=="shadow" and not app.arena_busy and r["assigned"] in app.shadow:
            other=next((k for k in DEFAULT_MODELS if k in app.shadow and k!=r["assigned"]),None)
            if other and not app.shadow[other].lock.locked():
                task=asyncio.create_task(shadow(run,other,grid,optimum))
                app.jobs.add(task);task.add_done_callback(app.jobs.discard)
        return JSONResponse(r)
    except HTTPException as exc:
        r.update(status="rejected",reason=exc.detail,http_status=exc.status_code);app.ledger.save(r);raise
    except Exception:
        r.update(status="failed",reason="dispatch_error");app.ledger.save(r);raise
    finally:
        if job.mode=="arena":app.arena_busy=False
        app.active.discard(who)


async def shadow(run,key,grid,optimum):
    result=await app.shadow[key].infer(grid,time.monotonic()+max(90,app.limit))
    path,reason=verify(grid,result.get("prediction",""),optimum)
    with app.ledger.db() as c:
        r=json.loads(c.execute("SELECT receipt FROM runs WHERE id=?",(run,)).fetchone()[0])
    r["shadow"]={"model":key,"path":path,"reason":result.get("error",reason),"model_ms":result.get("model_ms"),
                 "iterations":result.get("iterations",0)}
    app.ledger.save(r)


@app.get("/api/runs")
async def recent(request:Request):
    who=identity(request);await access(who)
    return app.ledger.recent(who)


@app.get("/api/runs/{run_id}")
async def receipt(request:Request,run_id:uuid.UUID):
    who=identity(request)
    await access(who)
    with app.ledger.db() as c:
        row=c.execute(f"SELECT receipt FROM runs WHERE id=? AND {participant_scope('receipt')}",
                      (str(run_id),who)).fetchone()
    if not row:raise HTTPException(404,"Run not found")
    return json.loads(row[0])


@app.get("/api/stream")
async def stream(request:Request):
    who=identity(request);await access(who)
    last=request.headers.get("last-event-id",request.query_params.get("after"))
    with app.ledger.db() as c:
        cursor=int(last) if last and last.isdigit() else c.execute("SELECT coalesce(max(seq),0) FROM feed").fetchone()[0]
    async def send():
        nonlocal cursor
        tick=0
        while not await request.is_disconnected():
            if tick%30==0:
                try: await access(who)
                except HTTPException: return
            for seq,payload in app.ledger.events(cursor,who):
                yield f"id: {seq}\ndata: {payload}\n\n";cursor=seq
            if tick%10==0: yield ": heartbeat\n\n"
            tick+=1
            await asyncio.sleep(1)
    return StreamingResponse(send(),media_type="text/event-stream",headers={"Cache-Control":"no-cache","X-Accel-Buffering":"no"})


@app.get("/api/evidence")
def evidence():
    p=STATE/"public-report.json"
    if not p.exists():return {"status":"awaiting_native_results"}
    report=json.loads(p.read_text())
    decision=STATE/("release-"+report["phase"]+".json")
    if decision.exists():
        state=json.loads(decision.read_text())
        if state["experiment"]==report["experiment"]:report["release"]=state
    return report

app.include_router(eval_routes(is_operator, identity, access))
@app.get("/",include_in_schema=False)
def workspace_home():
    return RedirectResponse("/workspace/")


app.mount("/",StaticFiles(directory=ROOT/"web",html=True),name="console")
