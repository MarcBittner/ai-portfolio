import time
from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from rollout import __version__, analyse, engine, evaluate, evidence, model, store

HERE = Path(__file__).parent
app = FastAPI(title="fleet-patch-rollout-verifier", version=__version__)
_eval_cache: dict = {}


@app.middleware("http")
async def session(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    store.set_session(request.headers.get("x-session", ""))
    return await call_next(request)


class Explain(BaseModel):
    use_model: bool = False
    simulate_bad: bool = False


class Decision(BaseModel):
    approve: bool


class PlanReq(BaseModel):
    strategy: str = "staged"


class WaveReq(BaseModel):
    bad_patch: bool = False


def _call(fn, *a):
    try:
        return fn(*a)
    except LookupError as e:
        raise HTTPException(404, str(e)) from e
    except (PermissionError, ValueError) as e:
        raise HTTPException(409, str(e)) from e


def _visitor(request: Request) -> str:
    v = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return v.split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "hosts": len(engine.fleet().hosts)}


@app.get("/api/fleet")
def fleet() -> dict:
    return {**engine.fleet_view(), "metrics": analyse.metrics(engine.fleet())}


@app.post("/api/plan")
def plan(body: PlanReq) -> dict:
    if body.strategy not in ("staged", "single"):
        raise HTTPException(422, "strategy must be staged or single")
    return _call(engine.make_plan, body.strategy)


@app.get("/api/plan")
def get_plan() -> dict:
    return {"plan": engine.S["plan"]}


@app.post("/api/plan/decide")
def plan_decide(body: Decision) -> dict:
    return _call(engine.decide_plan, body.approve)


@app.post("/api/waves/{index}/run")
def wave(index: int, body: WaveReq) -> dict:
    p = engine.S["plan"]
    if not p or not 0 <= index < len(p["waves"]):
        raise HTTPException(404, "unknown wave")
    return _call(engine.run_wave, index, body.bad_patch)


@app.get("/api/verify")
def verify() -> dict:
    return _call(engine.verification)


@app.post("/api/findings/{fid}/explain")
def explain(fid: str, body: Explain, request: Request) -> dict:
    res = engine.explain(fid, body.use_model, body.simulate_bad, _visitor(request))
    if res is None:
        raise HTTPException(404, "unknown finding")
    return res


@app.post("/api/proposals/{pid}/decide")
def decide(pid: str, body: Decision) -> dict:
    return _call(engine.decide, pid, body.approve)


@app.post("/api/proposals/{pid}/apply")
def apply(pid: str) -> dict:
    return _call(engine.apply, pid)


@app.get("/api/evidence")
def evidence_() -> dict:
    return {"record": evidence.record(engine.fleet()), "metrics": analyse.metrics(engine.fleet())}


@app.post("/api/evidence/monthly")
def monthly(body: Explain, request: Request) -> dict:
    return engine.monthly(body.use_model, body.simulate_bad, _visitor(request))


@app.post("/api/reset")
def reset() -> dict:
    engine.reset()
    return {"ok": True}


@app.get("/api/audit")
def audit() -> list[dict]:
    return list(store.current()["audit"])[:40]


@app.get("/api/eval")
def eval_() -> dict:
    if "r" not in _eval_cache:
        _eval_cache["r"] = evaluate.run()
    return _eval_cache["r"]


@app.get("/api/ops")
def ops() -> dict:
    return {"version": __version__, "uptime_s": int(time.time() - store.STARTED),
            "gateway_configured": bool(model.gateway_url()), "counters": store.COUNTERS}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
