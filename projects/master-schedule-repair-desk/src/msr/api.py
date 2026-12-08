import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from msr import __version__, draft, engine, gateway
from msr.data import COURSES, PERIODS, ROOMS, STUDENTS, TEACHERS

STATIC = Path(__file__).parent / "static"
JOBS: dict[str, dict] = {}
COUNTERS = {"worlds": 0, "model_calls": 0, "answers_rejected": 0}
_lock = threading.Lock()

app = FastAPI(title="master-schedule-repair-desk", version=__version__)


class Move(BaseModel):
    sec: str = Field(pattern=r"^S\d{2}$")
    period: int = Field(ge=1, le=len(PERIODS))
    room: str = Field(pattern=r"^[A-Z0-9]{3,4}$")
    teacher: str = Field(pattern=r"^T\d$")


class Req(BaseModel):
    scenarios: list[str] = Field(default_factory=list, max_length=len(engine.SCENARIOS))
    applied: list[Move] = Field(default_factory=list, max_length=40)


def _replay(body: Req):
    bad = [n for n in body.scenarios if n not in engine.SCENARIOS]
    if bad:
        raise HTTPException(422, f"unknown scenario {bad[0]}")
    try:
        return engine.replay(body.scenarios, [m.model_dump() for m in body.applied])
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "sections": len(engine._base()), "students": len(STUDENTS)}


@app.get("/api/state")
def state() -> dict:
    return {"gateway": bool(gateway.URL), "scenarios": engine.SCENARIOS, "periods": list(PERIODS),
            "rooms": {r: v[0] for r, v in ROOMS.items()}, "teachers": {k: v["name"] for k, v in TEACHERS.items()},
            "courses": {k: v[0] for k, v in COURSES.items()}}


@app.post("/api/world")
def world(body: Req) -> dict:
    sched, w = _replay(body)
    with _lock:
        COUNTERS["worlds"] += 1
    return engine.summary(sched, w) | {"grid": engine.grid(sched), "open": len(engine.violations(sched, w))}


def _spawn(fn) -> dict:
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 80:
        JOBS.pop(next(iter(JOBS)))

    def work():
        try:
            JOBS[job] = fn()
        except Exception as e:
            JOBS[job] = {"state": "done", "ok": False, "note": f"Model step failed ({type(e).__name__}). The solver's ranking stands."}

    threading.Thread(target=work, daemon=True).start()
    return {"job": job}


def _model_call(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[dict | None, dict]:
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=max_tokens)
    except RuntimeError as e:
        return None, {"state": "done", "ok": False, "note": f"Model not used: {e}. The solver's ranking stands."}
    with _lock:
        COUNTERS["model_calls"] += 1
    meta = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        return None, {"state": "done", "ok": False, "model": meta,
                      "note": "The gateway answered from its offline tier (no language model). The solver's ranking stands."}
    return g, {"state": "done", "model": meta}


def _reject() -> None:
    with _lock:
        COUNTERS["answers_rejected"] += 1


@app.post("/api/options")
def repair_options(body: Req, request: Request) -> dict:
    sched, w = _replay(body)
    o = engine.options(sched, w)
    if o["target"] is None:
        return {"target": None, "options": [], "message": "No open problems.", "job": None}
    cur = next(s for s in sched if s.id == o["target"])
    problem = next(v["text"] for v in engine.violations(sched, w) if v["sec"] == o["target"])
    if not o["options"]:
        return {"target": o["target"], "problem": problem, "options": [], "job": None,
                "message": (f"No legal move exists for {cur.id} ({COURSES[cur.course][0]}): nobody certified is free, "
                            "or no suitable room is open at a free period. The desk stops here and a person decides.")}
    opts = o["options"]
    visitor = _visitor(request)

    def work():
        g, base = _model_call(*draft.pick_prompt(problem, opts), visitor, 8)
        if g is None:
            return base
        j = draft.judge_pick(g["text"], opts)
        if not j["ok"]:
            _reject()
            return base | {"ok": False, "text": g["text"], "check": j["check"],
                           "note": f"Answer rejected by the check: {j['check']}. Nothing was applied."}
        return base | {"ok": True, "text": g["text"], "letter": j["letter"], "agrees": j["agrees"], "gap": j["gap"],
                       "move": {k: j["option"][k] for k in ("sec", "period", "room", "teacher")}}

    return {"target": o["target"], "problem": problem, "options": opts, "candidates": o["candidates"]} | _spawn(work)


@app.post("/api/notice")
def notice(body: Req, request: Request) -> dict:
    sched, w = _replay(body)
    if not body.applied:
        raise HTTPException(409, "apply at least one repair first")
    base = engine.grid(engine._base())
    was = {g["id"]: g for g in base}
    steps = []
    for g in engine.grid(sched):
        o = was[g["id"]]
        if (o["period"], o["room"], o["teacher"]) != (g["period"], g["room"], g["teacher"]):
            bits = [f"period {o['period']} to {g['period']}" if o["period"] != g["period"] else "",
                    f"{o['room']} to {g['room']}" if o["room"] != g["room"] else "",
                    f"{o['teacher_name']} to {g['teacher_name']}" if o["teacher"] != g["teacher"] else ""]
            steps.append(f"{g['id']} {g['name']}: " + ", ".join(b for b in bits if b))
    s = engine.summary(sched, w)
    facts = draft.notice_facts(steps, s["unmet"], s["total"], len(s["violations"]))
    visitor = _visitor(request)

    def work():
        g, base_ = _model_call(draft.NOTICE_SYSTEM, f"Facts: {facts}\nNote:", visitor, 90)
        if g is None:
            return base_
        ok, why = draft.verify_notice(g["text"], facts)
        if not ok:
            _reject()
        return base_ | {"ok": ok, "text": g["text"], "check": why,
                        "note": "" if ok else f"Draft rejected by the check: {why}. The facts above stand."}

    return {"facts": facts} | _spawn(work)


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@lru_cache(maxsize=1)
def _check() -> dict:
    rows = engine.selftest()
    return {"selftest": rows, "selftest_ok": all(r["ok"] for r in rows), "eval": engine.evalset(), "guards": draft.guard_cases()}


@app.get("/api/check")
def check() -> dict:
    return _check()


@app.get("/api/metrics")
def metrics() -> dict:
    return COUNTERS | {"time": int(time.time())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
