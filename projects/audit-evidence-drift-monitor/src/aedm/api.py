import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from aedm import __version__, draft, engine, gateway
from aedm.library import CONTROLS, REQUESTS, WEEKS

STATIC = Path(__file__).parent / "static"
JOBS: dict[str, dict] = {}
COUNTERS = {"views": 0, "model_calls": 0, "drafts_rejected": 0}
_lock = threading.Lock()

app = FastAPI(title="audit-evidence-drift-monitor", version=__version__)


class Ask(BaseModel):
    question: str = Field(min_length=8, max_length=200)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _week(w: int) -> int:
    try:
        return engine.week_index(w)
    except ValueError:
        raise HTTPException(404, "unknown week") from None


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "controls": len(CONTROLS)}


@app.get("/api/state")
def state() -> dict:
    return {"weeks": [d.isoformat() for d in WEEKS], "gateway": bool(gateway.URL), "requests": REQUESTS,
            "controls": [{k: c[k] for k in ("id", "title", "owner", "source", "maps")} for c in CONTROLS]}


@app.get("/api/week/{w}")
def week(w: int) -> dict:
    w = _week(w)
    with _lock:
        COUNTERS["views"] += 1
    return {"week": w, "as_of": WEEKS[w].isoformat(), "controls": engine.control_rows(w), "drift": engine.drift(w),
            "clusters": engine.clusters(w), "coverage": engine.coverage(w)}


@app.get("/api/trend")
def trend() -> list[dict]:
    return engine.trend()


def _model_call(system: str, prompt: str, visitor: str) -> tuple[dict | None, dict]:
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=60)
    except RuntimeError as e:
        return None, {"state": "done", "ok": False, "note": f"Model not used: {e}. The plain text from the evidence stands."}
    with _lock:
        COUNTERS["model_calls"] += 1
    meta = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        return None, {"state": "done", "ok": False, "model": meta,
                      "note": "The gateway answered from its offline tier (no language model). The plain text from the evidence stands."}
    return g, {"state": "done", "model": meta}


def _finish(g: dict, base: dict, ok: bool, why: str) -> dict:
    if not ok:
        with _lock:
            COUNTERS["drafts_rejected"] += 1
    return base | {"ok": ok, "text": g["text"], "check": why,
                   "note": "" if ok else f"Draft rejected by the check: {why}. The plain text from the evidence stands."}


def _spawn(fn) -> dict:
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 80:
        JOBS.pop(next(iter(JOBS)))

    def work():
        try:
            JOBS[job] = fn()
        except Exception as e:
            JOBS[job] = {"state": "done", "ok": False, "note": f"Model step failed ({type(e).__name__}). The plain text stands."}

    threading.Thread(target=work, daemon=True).start()
    return {"job": job}


@app.post("/api/week/{w}/note/{key}")
def start_note(w: int, key: str, request: Request) -> dict:
    w = _week(w)
    c = next((x for x in engine.clusters(w) if x["key"] == key), None)
    if not c:
        raise HTTPException(404, "no such cause in this week")
    visitor = _visitor(request)

    def work():
        system, prompt = draft.note_prompt(c)
        g, base = _model_call(system, prompt, visitor)
        if g is None:
            return base
        return _finish(g, base, *draft.verify_note(g["text"], c)) | {"facts": draft.note_facts(c)}

    return _spawn(work)


@app.post("/api/week/{w}/ask")
def ask(w: int, body: Ask, request: Request) -> dict:
    w = _week(w)
    q = body.question.strip()
    plan = engine.request_plan(w, q)
    if plan["kind"] != "evidence":
        return {"plan": plan, "job": None}
    visitor = _visitor(request)

    def work():
        system, prompt = draft.request_prompt(plan, q)
        g, base = _model_call(system, prompt, visitor)
        return base if g is None else _finish(g, base, *draft.verify_answer(g["text"], plan))

    return {"plan": plan} | _spawn(work)


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@lru_cache(maxsize=1)
def _selftest() -> list[dict]:
    return engine.selftest()


@app.get("/api/check")
def check() -> dict:
    rows = _selftest()
    ev = engine.evalset()
    return {"selftest": rows, "selftest_ok": all(r["ok"] for r in rows), "eval": ev}


@app.get("/api/metrics")
def metrics() -> dict:
    return COUNTERS | {"time": int(time.time())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
