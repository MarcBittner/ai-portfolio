import json
import os
import subprocess
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import agents, creds, manifest, sandbox, scheduler
from .samples import SAMPLES
from .store import Store

WORKERS = int(os.environ.get("WORKERS", "2"))
TENANTS = ("acme", "globex")


class Pool:
    """Keeps WORKERS runner processes alive, replacing any that die, as a Job controller would."""

    def __init__(self):
        self.pods: dict[str, subprocess.Popen] = {}
        self.born = 0
        self.replaced: list[str] = []
        self.stop = threading.Event()

    def spawn(self):
        self.born += 1
        name = f"pod-{self.born}"
        self.pods[name] = subprocess.Popen([sys.executable, "-m", "runplane.worker", name])

    def watch(self):
        while not self.stop.wait(0.5):
            for name, process in list(self.pods.items()):
                if process.poll() is not None:
                    del self.pods[name]
                    self.replaced = (self.replaced + [f"{name} exited ({process.returncode})"])[-5:]
                    self.spawn()

    def start(self):
        for _ in range(WORKERS):
            self.spawn()
        threading.Thread(target=self.watch, daemon=True).start()

    def close(self):
        self.stop.set()
        for process in self.pods.values():
            process.terminate()


pool = Pool()
sandbox_slot = threading.Semaphore(1)
eval_lock = threading.Lock()
eval_cache: dict = {}


@asynccontextmanager
async def lifespan(app):
    app.state.store = Store()
    if WORKERS:
        pool.start()
    yield
    pool.close()


app = FastAPI(title="durable-agent-run-sandbox", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
def invalid(request: Request, exc: RequestValidationError):
    """Without the text that was sent: half a surrogate pair in it cannot be encoded."""
    return JSONResponse({"detail": [{k: e[k] for k in ("type", "loc", "msg")} for e in exc.errors()]}, 422)


class RunRequest(BaseModel):
    kind: str
    tenant: str = "acme"
    kill: str | None = None


class Code(BaseModel):
    code: str = Field(max_length=4000)


class Access(BaseModel):
    kind: str
    tenant: str
    scope: str
    target_tenant: str


@app.get("/health")
def health():
    return {"status": "ok", "workers": len(pool.pods)}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/info")
def info():
    return {"kinds": agents.KINDS, "tenants": TENANTS, "scopes": creds.SCOPES,
            "samples": {k: {"title": t, "expect": e, "code": c} for k, (t, e, c) in SAMPLES.items()},
            "model": "gateway" if os.environ.get("LLM_GATEWAY_URL") else "offline"}


@app.post("/api/runs")
def start(body: RunRequest, request: Request):
    if body.kind not in agents.KINDS or body.tenant not in TENANTS:
        raise HTTPException(422, "unknown agent or tenant")
    if body.kill not in (None, "query", "sandbox", "effect"):
        raise HTTPException(422, "unknown kill point")
    store: Store = app.state.store
    if store.rows("SELECT COUNT(*) AS n FROM runs WHERE state IN ('queued','running')")[0]["n"] >= 8:
        raise HTTPException(429, "the queue is full, try again in a minute")
    visitor = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    return {"id": store.enqueue(body.tenant, body.kind, {"kill": body.kill, "visitor": visitor})}


@app.get("/api/runs/{run_id}")
def read(run_id: str):
    run = app.state.store.run(run_id)
    if run is None:
        raise HTTPException(404, "no such run")
    run["options"].pop("visitor", None)
    run["manifest"] = manifest.render(run_id, run["tenant"], run["kind"])
    run["pods"] = {"alive": sorted(pool.pods), "replaced": pool.replaced}
    run["now"] = time.time()
    return run


@app.post("/api/sandbox")
def execute(body: Code):
    if not sandbox_slot.acquire(blocking=False):
        raise HTTPException(429, "the sandbox is busy, try again")
    try:
        return sandbox.run(body.code)
    finally:
        sandbox_slot.release()


@app.post("/api/access")
def access(body: Access):
    if body.kind not in creds.SCOPES:
        raise HTTPException(422, "unknown agent")
    token = creds.mint("demo", body.tenant, creds.SCOPES[body.kind])
    try:
        claims = creds.check(token, body.scope, body.target_tenant)
        return {"allowed": True, "reason": "token covers this", "claims": claims}
    except creds.Denied as exc:
        return {"allowed": False, "reason": str(exc)}


@app.get("/api/fairness")
def fairness():
    return {policy: scheduler.simulate(policy) for policy in ("fifo", "fair")}


@app.get("/api/eval")
def evaluate():
    if eval_cache:
        return eval_cache
    if not eval_lock.acquire(blocking=False):
        raise HTTPException(429, "the eval is already running, try again in a minute")
    try:
        if not eval_cache:
            # in a subprocess: the durability cases change the model setting
            env = {k: v for k, v in os.environ.items() if k not in ("LLM_GATEWAY_URL", "DATABASE_URL")}
            out = subprocess.run([sys.executable, "-c", "import json; from runplane import evals; "
                                  "print(json.dumps(evals.evaluate()))"],
                                 env=env, capture_output=True, text=True, timeout=180, check=True)
            eval_cache.update(json.loads(out.stdout.strip().splitlines()[-1]))
    finally:
        eval_lock.release()
    return eval_cache


