import threading
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from sor import __version__, ai, engine, gateway
from sor.data import FINDINGS, FLAG_CHANGES

STATIC = Path(__file__).parent / "static"
JOBS: dict[str, dict] = {}
COUNTERS = {"model_calls": 0, "replies_rejected": 0}
_lock = threading.Lock()
BY_ID = {f["id"]: f for f in FINDINGS}

app = FastAPI(title="security-ownership-router", version=__version__)


class State(BaseModel):
    # the server holds no per-visitor state
    verdicts: dict[str, str] = Field(default_factory=dict, max_length=20)
    decisions: dict[str, str] = Field(default_factory=dict, max_length=20)
    fixed: list[str] = Field(default_factory=list, max_length=20)


class Chain(BaseModel):
    chain: list[dict] = Field(default_factory=list, max_length=200)
    entry: dict | None = None
    head: str | None = Field(None, max_length=64)


def _posture(s: State) -> dict:
    return engine.posture({k: v for k, v in s.verdicts.items() if v in engine.VERDICTS},
                          {k: v for k, v in s.decisions.items() if v in ("real", "noise")}, s.fixed)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _count(key: str) -> None:
    with _lock:
        COUNTERS[key] += 1


def _spawn(fn) -> dict:
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 200:
        JOBS.pop(next(iter(JOBS)))

    def work():
        try:
            JOBS[job] = {"state": "done"} | fn()
        except Exception as e:
            JOBS[job] = {"state": "done", "failed": f"model step failed ({type(e).__name__})"}

    threading.Thread(target=work, daemon=True).start()
    return {"job": job}


def _ask(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str | None, dict]:
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=max_tokens)
    except RuntimeError as e:
        return None, {"note": f"Model not used: {e}"}
    _count("model_calls")
    meta = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        return None, {"model": meta, "note": "The gateway answered from its offline tier (no language model)"}
    return g["text"], {"model": meta}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "findings": len(FINDINGS)}


@app.get("/api/state")
def state() -> dict:
    chain: list[dict] = []
    for c in FLAG_CHANGES:
        chain = engine.append(chain, {"kind": "flag change"} | c)
    return {"gateway": bool(gateway.URL), "chain": chain, "alerts": engine.flag_alerts(FLAG_CHANGES),
            "incident": ai.INCIDENT_FACTS}


@app.post("/api/posture")
def posture(body: State) -> dict:
    p = _posture(body)
    return p | {"quarterly": engine.quarterly(p)}


@app.post("/api/triage/{fid}")
def triage(fid: str, request: Request) -> dict:
    f = BY_ID.get(fid)
    if not f:
        raise HTTPException(404, "unknown finding")
    visitor = _visitor(request)

    def work():
        text, meta = _ask(ai.TRIAGE, f["text"], visitor, 6)
        verdict = engine.parse_verdict(text) if text else None
        if text and not verdict:
            _count("replies_rejected")
            meta["note"] = f"Reply is not one of the three words: {text[:60]!r}"
        return meta | {"verdict": verdict, "truth": f["truth"]}

    return _spawn(work)


@app.post("/api/brief")
def brief(request: Request) -> dict:
    visitor = _visitor(request)

    def work():
        text, meta = _ask(ai.BRIEF, ai.INCIDENT_FACTS, visitor, 120)
        if not text:
            return meta
        why = ai.verify_brief(text)
        if why:
            _count("replies_rejected")
        return meta | {"text": text, "accepted": not why, "check": why}

    return _spawn(work)


@app.post("/api/log/append")
def log_append(body: Chain) -> dict:
    if body.entry is None:
        raise HTTPException(422, "entry is required")
    check = engine.verify(body.chain)
    if not check["ok"]:
        raise HTTPException(409, f"refusing to append to a broken chain: {check['why']}")
    return {"chain": engine.append(body.chain, body.entry)}


@app.post("/api/log/verify")
def log_verify(body: Chain) -> dict:
    return engine.verify(body.chain, body.head)


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.get("/api/check")
def check() -> dict:
    return engine.evaluate()


@app.get("/api/metrics")
def metrics() -> dict:
    return COUNTERS | {"time": int(time.time())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
