import asyncio
import json
import os
import secrets
import sys
import time
from pathlib import Path
from .tasks import ROOT, STATE


class Worker:
    def __init__(self, key, spec):
        self.key, self.spec = key, spec
        self.process = None
        self.lock = asyncio.Lock()
        self.reaping = set()

    async def start(self):
        if self.process and self.process.returncode is None:
            return
        interpreter = {"hrm": "HRM_PYTHON", "ebr-maze": "EBR_PYTHON", "ebr-sudoku": "EBR_PYTHON", "ebr-maze-five": "EBR_PYTHON",
                       "wsp-sudoku": "WSP_PYTHON", "trm-alpha": "TRM_PYTHON",
                       "fprm-64": "FPRM_PYTHON", "fprm-256": "FPRM_PYTHON"}.get(self.key)
        python = os.getenv(interpreter, sys.executable) if interpreter else sys.executable
        env = {**os.environ, "OPENBLAS_NUM_THREADS":"1", "OMP_NUM_THREADS":"1"}
        self.process = await asyncio.create_subprocess_exec(python, "-u", "-m", "harness.worker", self.spec["entry"],
                      cwd=ROOT, env=env, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
        try:
            line = await asyncio.wait_for(self.process.stdout.readline(), 120)
            if not line or not json.loads(line).get("ready"):
                raise RuntimeError(f"{self.key} worker startup failed")
        except BaseException:
            self.retire()
            raise

    async def infer(self, grid, deadline):
        try:
            async with asyncio.timeout_at(asyncio.get_running_loop().time() + max(0, deadline-time.monotonic())):
                async with self.lock:
                    try:
                        await self.start()
                        data = {"input":grid, "seconds":max(0,deadline-time.monotonic())}
                        self.process.stdin.write((json.dumps(data)+"\n").encode())
                        await self.process.stdin.drain()
                        line = await self.process.stdout.readline()
                        if not line: raise RuntimeError("worker_exit")
                        return json.loads(line)
                    except (asyncio.CancelledError, OSError, ValueError, RuntimeError):
                        self.retire()
                        raise
        except TimeoutError:
            return {"error":"inference_deadline"}
        except (OSError, ValueError, RuntimeError):
            return {"error":"worker_unavailable"}

    def retire(self):
        process,self.process=self.process,None
        if process is None:return
        if process.returncode is None:
            try:process.kill()
            except ProcessLookupError:pass
        reaper=asyncio.create_task(process.wait())
        self.reaping.add(reaper)
        reaper.add_done_callback(self.reaping.discard)

    async def stop(self):
        self.retire()
        if self.reaping:await asyncio.gather(*list(self.reaping),return_exceptions=True)


def settings():
    import hashlib
    STATE.mkdir(parents=True, exist_ok=True)
    f = STATE/"session.key"
    try:
        with f.open("x") as out: out.write(secrets.token_hex(32))
    except FileExistsError: pass
    key = f.read_text().strip()
    config = json.loads((STATE/"sdk.json").read_text())
    if os.name == "nt" and config.get("url", "").startswith("http://localhost:"):
        config["url"] = config["url"].replace("http://localhost:", "http://127.0.0.1:", 1)
    config["session"] = key
    config["sim_token"] = hashlib.sha256(("sim."+key).encode()).hexdigest()
    return config
