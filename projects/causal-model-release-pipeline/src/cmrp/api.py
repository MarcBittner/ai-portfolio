import threading
import uuid
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from cmrp import __version__, data, evaluation, gateway, pipeline, reviewer

STATIC = Path(__file__).parent / "static"
SESSIONS: OrderedDict[str, pipeline.Session] = OrderedDict()
JOBS: dict[str, dict] = {}
COUNTERS = {"runs": 0, "drift_checks": 0, "reviews": 0, "model_calls": 0}
_lock = threading.Lock()

app = FastAPI(title="causal-model-release-pipeline", version=__version__)


class BatchIn(BaseModel):
    batch: str


class EffectIn(BaseModel):
    treat: str = "spend"
    outcome: str = "signups"
    delta: float = Field(default=10, ge=-50, le=50)


class ReviewIn(BaseModel):
    run: int
    use_model: bool = False
    reply: str | None = Field(default=None, max_length=200)


def _session(sid: str) -> pipeline.Session:
    sid = (sid or "anon")[:40]
    with _lock:
        if sid not in SESSIONS:
            SESSIONS[sid] = pipeline.Session()
            while len(SESSIONS) > 40:
                SESSIONS.popitem(last=False)
        SESSIONS.move_to_end(sid)
        return SESSIONS[sid]


def _batch(name: str) -> str:
    if name not in data.BATCHES:
        raise HTTPException(404, "unknown batch")
    return name


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _ask(job: str, run: dict, visitor: str) -> None:
    system, prompt = reviewer.build_prompt(run)
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=30)
    except RuntimeError as e:
        JOBS[job] = {"state": "done", "used": False, "note": f"Model not used: {e}. The gate's verdict stands."}
        return
    with _lock:
        COUNTERS["model_calls"] += 1
    meta = {"state": "done", "tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"], "raw": g["text"]}
    if g["tier"] == "offline":
        JOBS[job] = meta | {"used": False, "note": "The gateway answered from its offline tier (no language model), so there is no review to judge; the gate's verdict stands."}
        return
    JOBS[job] = meta | {"used": True, "result": reviewer.judge(run["code_verdict"], reviewer.parse(g["text"]), f"model ({g['tier']})")}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "batches": len(data.BATCHES)}


@app.get("/api/state")
def state(x_session: str = Header(default="")) -> dict:
    s = _session(x_session)
    return {"batches": {k: v["blurb"] for k, v in data.BATCHES.items()}, "versions": s.versions, "champion": s.champion, "runs": s.runs,
            "world": s.world, "gateway": bool(gateway.URL),
            "gates": {"min_rows": pipeline.MIN_ROWS, "stability": pipeline.STAB, "coverage": pipeline.COVER, "latent_gain": pipeline.LATENT_GAIN}}


@app.post("/api/run")
def run(body: BatchIn, x_session: str = Header(default="")) -> dict:
    s = _session(x_session)
    with _lock:
        COUNTERS["runs"] += 1
    return s.run(_batch(body.batch))


@app.post("/api/drift")
def drift(body: BatchIn, x_session: str = Header(default="")) -> dict:
    with _lock:
        COUNTERS["drift_checks"] += 1
    return _session(x_session).drift(_batch(body.batch))


@app.post("/api/rollback")
def rollback(x_session: str = Header(default="")) -> dict:
    return _session(x_session).rollback()


@app.post("/api/reset")
def reset(x_session: str = Header(default="")) -> dict:
    with _lock:
        SESSIONS[(x_session or "anon")[:40]] = pipeline.Session()
    return {"ok": True}


@app.get("/api/serve/forecast")
def serve_forecast(x_session: str = Header(default="")) -> dict:
    return _session(x_session).forecast()


@app.post("/api/serve/effect")
def serve_effect(body: EffectIn, x_session: str = Header(default="")) -> dict:
    if body.treat not in data.COLS or body.outcome not in data.COLS:
        raise HTTPException(422, "unknown variable")
    return _session(x_session).effect(body.treat, body.outcome, body.delta)


@app.post("/api/review")
def review(body: ReviewIn, request: Request, x_session: str = Header(default="")) -> dict:
    s = _session(x_session)
    runs = [r for r in s.runs if r["id"] == body.run and "code_verdict" in r]
    if not runs:
        raise HTTPException(404, "run not found or it was blocked before the gate")
    r = runs[0]
    with _lock:
        COUNTERS["reviews"] += 1
    if body.reply is not None:
        return {"result": reviewer.judge(r["code_verdict"], reviewer.parse(body.reply), "pasted reply")}
    if not body.use_model:
        return {"result": {"source": "gate", "outcome": "gate only", "final": r["code_verdict"]}}
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 50:
        JOBS.pop(next(iter(JOBS)))
    threading.Thread(target=_ask, args=(job, r, _visitor(request)), daemon=True).start()
    return {"job": job}


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluation.evaluate()


@app.get("/api/eval")
def eval_report() -> dict:
    return _eval()


@app.get("/api/metrics")
def metrics() -> dict:
    return COUNTERS | {"sessions": len(SESSIONS)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
