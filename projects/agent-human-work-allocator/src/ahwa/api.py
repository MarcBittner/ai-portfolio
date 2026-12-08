import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ahwa import __version__, draft, engine, gateway
from ahwa.library import CLASSES, INITIATIVES, INTAKE_SAMPLES, SCENARIOS

STATIC = Path(__file__).parent / "static"
JOBS: dict[str, dict] = {}
COUNTERS = {"plans": 0, "model_calls": 0, "drafts_rejected": 0}
_lock = threading.Lock()

app = FastAPI(title="agent-human-work-allocator", version=__version__)


class Scn(BaseModel):
    scenarios: list[str] = Field(default_factory=list, max_length=len(SCENARIOS))
    force: dict[str, str] = Field(default_factory=dict, max_length=20)


class Intake(Scn):
    text: str = Field(min_length=8, max_length=400)
    value: int = Field(default=60, ge=0, le=100)


def _scn(names: list[str]) -> frozenset[str]:
    bad = [n for n in names if n not in SCENARIOS]
    if bad:
        raise HTTPException(422, f"unknown scenario {bad[0]}")
    return frozenset(names)


def _force(f: dict[str, str]) -> dict[str, str]:
    for v in f.values():
        if v not in (engine.HUMAN, engine.DRAFTED, engine.AUTO):
            raise HTTPException(422, f"unknown mode {v}")
    return f


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "items": len(engine.items())}


@app.get("/api/state")
def state() -> dict:
    return {"gateway": bool(gateway.URL), "scenarios": SCENARIOS, "samples": INTAKE_SAMPLES,
            "initiatives": INITIATIVES, "classes": CLASSES}


@app.post("/api/plan")
def plan(body: Scn) -> dict:
    with _lock:
        COUNTERS["plans"] += 1
    p = engine.plan(_scn(body.scenarios), forced=_force(body.force))
    return p | {"diff": engine.diff(engine.plan(), p)}


def _spawn(fn) -> dict:
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 80:
        JOBS.pop(next(iter(JOBS)))

    def work():
        try:
            JOBS[job] = fn()
        except Exception as e:
            JOBS[job] = {"state": "done", "ok": False, "note": f"Model step failed ({type(e).__name__}). The plain result stands."}

    threading.Thread(target=work, daemon=True).start()
    return {"job": job}


def _model_call(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[dict | None, dict]:
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=max_tokens)
    except RuntimeError as e:
        return None, {"state": "done", "ok": False, "note": f"Model not used: {e}. The plain result from the data stands."}
    with _lock:
        COUNTERS["model_calls"] += 1
    meta = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        return None, {"state": "done", "ok": False, "model": meta,
                      "note": "The gateway answered from its offline tier (no language model). The plain result stands."}
    return g, {"state": "done", "model": meta}


def _verdict(g: dict, base: dict, ok: bool, why: str) -> dict:
    if not ok:
        with _lock:
            COUNTERS["drafts_rejected"] += 1
    return base | {"ok": ok, "text": g["text"], "check": why,
                   "note": "" if ok else f"Rejected by the check: {why}. The plain result stands."}


@app.post("/api/intake")
def intake(body: Intake, request: Request) -> dict:
    scn = _scn(body.scenarios)
    base_plan = engine.plan(scn)
    kw = engine.baseline(body.text)
    visitor = _visitor(request)

    def reflow(rec: dict) -> dict:
        p = engine.plan(scn, [engine.intake_item(body.value, rec)])
        row = next(r for r in p["items"] if r["id"] == "N1")
        return {"rec": rec, "row": row, "diff": engine.diff(base_plan, p), "plan": p}

    out = {"keyword": kw, "baseline": reflow(kw)}

    def work():
        g, base = _model_call(draft.INTAKE_SYSTEM, f"Request: {body.text}\nAnswer:", visitor, 24)
        if g is None:
            return base
        got = engine.parse_answer(g["text"])
        if not got:
            return _verdict(g, base, False, "answer is not in the form initiative=...; class=...; blast=...")
        safe = got | {"initiative": engine.merge_initiative(got["initiative"], kw), "cls": engine.merge_class(got["cls"], kw["cls"]), "blast": engine.merge_blast(got["blast"], kw["blast"])}
        return _verdict(g, base, True, "") | {
            "parsed": got, "applied": safe, "model_flow": reflow(safe),
            "raised": safe != got, "agrees": got == {k: kw[k] for k in got}}

    return out | _spawn(work)


@app.post("/api/board")
def board(body: Scn, request: Request) -> dict:
    p = engine.plan(_scn(body.scenarios), forced=_force(body.force))
    visitor = _visitor(request)
    facts = draft.board_facts(p)

    def work():
        g, base = _model_call(*draft.board_prompt(p), visitor, 90)
        return (base if g is None else _verdict(g, base, *draft.verify_board(g["text"], p))) | {"facts": facts}

    return {"facts": facts} | _spawn(work)


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@lru_cache(maxsize=1)
def _check() -> dict:
    rows = engine.selftest()
    return {"selftest": rows, "selftest_ok": all(r["ok"] for r in rows), "intake_eval": engine.evalset(),
            "guards": draft.guard_cases(engine.plan())}


@app.get("/api/check")
def check() -> dict:
    return _check()


@app.get("/api/metrics")
def metrics() -> dict:
    return COUNTERS | {"time": int(time.time())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
