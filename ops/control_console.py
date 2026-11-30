"""Opt-in, loopback browser console for reviewed native study changes."""
from hashlib import sha256
import hmac
import json
from pathlib import Path
import re
import secrets
from subprocess import TimeoutExpired
from threading import Lock
import time
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from harness.eval.native import registered
from .native_eval import apply, plan


COOKIE = "maze_control"
LIFETIME = 15 * 60
ASSETS = Path(__file__).with_name("console")


class SignIn(BaseModel):
    key: str = Field(min_length=1,max_length=128)


class Action(BaseModel):
    action: Literal["start", "close", "quarantine", "restore"]
    study: str = Field(pattern=r"^[a-z][a-z0-9-]{1,30}$")


class Decision(Action):
    digest: str = Field(pattern=r"^[0-9a-f]{16}$")


def provision(directory):
    directory.mkdir(parents=True,exist_ok=True)
    for key in ("signing", "reviewer", "operator"):
        path = directory/key
        try:
            with path.open("x",encoding="ascii") as stream:
                stream.write(secrets.token_hex(32))
            path.chmod(0o600)
        except FileExistsError:
            pass


def create_app(origin, directory):
    target = urlsplit(origin)
    if (target.scheme not in {"http","https"} or not target.hostname or target.username or target.password
        or target.path or target.query or target.fragment):
        raise ValueError("Configure an exact control console origin")
    app = FastAPI(title="Maze Relay operator console",docs_url=None,redoc_url=None,openapi_url=None)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=[target.hostname])
    keyring = {role:(directory/role).read_text(encoding="ascii").strip().encode() for role in ("signing","reviewer","operator")}
    if len(set(keyring.values())) != len(keyring) or any(len(key) != 64 for key in keyring.values()):
        raise ValueError("Console credentials must be provisioned and distinct")
    write_lock = Lock()

    def sign(body):
        return hmac.new(keyring["signing"],body.encode(),sha256).hexdigest()

    def authorize(request, *, write=False):
        value = request.cookies.get(COOKIE,"")
        match = re.fullmatch(r"(reviewer|operator)\.(\d{1,12})\.([a-f0-9]{64})", value)
        if not match or int(match[2]) <= time.time() or not hmac.compare_digest(match[3],sign(value.rsplit(".",1)[0])):
            raise HTTPException(401,"Sign in to the operator console")
        if write and match[1] != "operator":
            raise HTTPException(403,"The operator role is required")
        return match[1]

    def confirm_origin(request):
        if request.headers.get("origin") != origin:
            raise HTTPException(403,"Use the configured console origin")

    def check_study(study):
        if study not in registered():
            raise HTTPException(404,"Unknown task-generic study")

    @app.middleware("http")
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.post("/api/session")
    def login(data:SignIn,request:Request):
        confirm_origin(request)
        role = next((role for role in ("reviewer","operator") if hmac.compare_digest(data.key.encode(),keyring[role])),None)
        if role is None:
            raise HTTPException(401,"Invalid console credential")
        body = f"{role}.{int(time.time())+LIFETIME}"
        response = JSONResponse({"role":role})
        response.set_cookie(COOKIE,f"{body}.{sign(body)}",max_age=LIFETIME,httponly=True,samesite="strict",secure=target.scheme=="https")
        return response

    @app.get("/api/session")
    def session(request:Request):
        role = authorize(request)
        return {"role":role,"studies":sorted(registered())}

    @app.post("/api/logout")
    def logout(request:Request):
        confirm_origin(request)
        response = JSONResponse({"signed_out":True})
        response.delete_cookie(COOKIE,httponly=True,samesite="strict",secure=target.scheme=="https")
        return response

    @app.post("/api/proposal")
    def propose(data:Action,request:Request):
        confirm_origin(request)
        authorize(request)
        check_study(data.study)
        try:
            return plan(data.action,data.study)
        except ValueError as error:
            raise HTTPException(409,str(error)) from error
        except (RuntimeError, TimeoutExpired) as error:
            raise HTTPException(503,"Native proposal unavailable. Inspect the Flagsmith service.") from error

    @app.post("/api/decision")
    def decide(data:Decision,request:Request):
        confirm_origin(request)
        authorize(request,write=True)
        check_study(data.study)
        if not write_lock.acquire(blocking=False):
            raise HTTPException(409,"A decision is in progress. Read the native state before retrying.")
        try:
            return apply(data.action,data.study,data.digest,actor="browser-operator")
        except ValueError as error:
            raise HTTPException(409,str(error)) from error
        except (RuntimeError, TimeoutExpired) as error:
            raise HTTPException(503,"Decision readback unavailable. Check native Flagsmith before retrying.") from error
        finally:
            write_lock.release()

    app.mount("/",StaticFiles(directory=ASSETS,html=True),name="console")
    return app


if __name__ == "__main__":
    from argparse import ArgumentParser
    import uvicorn

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--keys",type=Path,required=True)
    parser.add_argument("--origin",default="http://127.0.0.1:8799")
    parser.add_argument("--bind",default="127.0.0.1")
    parser.add_argument("--provision",action="store_true")
    args = parser.parse_args()
    if args.provision:
        provision(args.keys)
    else:
        uvicorn.run(create_app(args.origin,args.keys),host=args.bind,port=8799,access_log=False)
