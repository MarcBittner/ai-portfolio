import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from rcn import __version__, draft, engine, gateway
from rcn.library import INTAKE_SAMPLES, REQUESTS, SCENARIOS, SIZES, TEAMS

STATIC = Path(__file__).parent / "static"
JOBS: dict[str, dict] = {}
COUNTERS = {"plans": 0, "model_calls": 0, "drafts_rejected": 0}
_lock = threading.Lock()

app = FastAPI(title="roadmap-capacity-negotiator", version=__version__)


class Scn(BaseModel):
    scenarios: list[str] = Field(default_factory=list, max_length=len(SCENARIOS))


class Intake(BaseModel):
    text: str = Field(min_length=8, max_length=400)
    arr: int = Field(default=100, ge=0, le=5000)
    source: str = Field(default="Sales", pattern="^(Sales|Support|Marketing|Compliance|Product|Finance|CTO)$")
    scenarios: list[str] = Field(default_factory=list, max_length=len(SCENARIOS))
    team: str | None = None
    size: str | None = None


def _scn(names: list[str]) -> frozenset[str]:
    bad = [n for n in names if n not in SCENARIOS]
    if bad:
        raise HTTPException(422, f"unknown scenario {bad[0]}")
    return frozenset(names)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "requests": len(REQUESTS)}


@app.get("/api/state")
def state() -> dict:
    return {"gateway": bool(gateway.URL), "scenarios": SCENARIOS, "samples": INTAKE_SAMPLES,
            "teams": {k: v["name"] for k, v in TEAMS.items()}, "sizes": SIZES}


@app.post("/api/plan")
def plan(body: Scn) -> dict:
    with _lock:
        COUNTERS["plans"] += 1
    p = engine.plan(_scn(body.scenarios))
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
            JOBS[job] = {"state": "done", "ok": False, "note": f"Model step failed ({type(e).__name__}). The plain text stands."}

    threading.Thread(target=work, daemon=True).start()
    return {"job": job}


def _model_call(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[dict | None, dict]:
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=max_tokens)
    except RuntimeError as e:
        return None, {"state": "done", "ok": False, "note": f"Model not used: {e}. The plain text from the data stands."}
    with _lock:
        COUNTERS["model_calls"] += 1
    meta = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        return None, {"state": "done", "ok": False, "model": meta,
                      "note": "The gateway answered from its offline tier (no language model). The plain text from the data stands."}
    return g, {"state": "done", "model": meta}


def _verdict(g: dict, base: dict, ok: bool, why: str) -> dict:
    if not ok:
        with _lock:
            COUNTERS["drafts_rejected"] += 1
    return base | {"ok": ok, "text": g["text"], "check": why,
                   "note": "" if ok else f"Draft rejected by the check: {why}. The plain text from the data stands."}


@app.post("/api/intake")
def intake(body: Intake, request: Request) -> dict:
    scn = _scn(body.scenarios)
    base_plan = engine.plan(scn)
    kw = engine.baseline(body.text)
    visitor = _visitor(request)

    def reflow(team: str, size: str) -> dict:
        p = engine.plan(scn, [engine.intake_item(body.arr, body.source, team, size)])
        return {"team": team, "size": size, "weeks": SIZES[size], "diff": engine.diff(base_plan, p), "plan": p}

    kw_team = kw["team"] or "control"
    out = {"keyword": kw | {"team": kw["team"]}, "baseline": reflow(kw_team, kw["size"])}
    if body.team and body.size:
        if body.team not in TEAMS or body.size not in SIZES:
            raise HTTPException(422, "unknown team or size")
        return out | {"job": None}

    def work():
        g, base = _model_call(draft.INTAKE_SYSTEM, f"Request: {body.text}\nAnswer:", visitor, 14)
        if g is None:
            return base
        got = engine.parse_answer(g["text"])
        if not got:
            return _verdict(g, base, False, "answer is not in the form team=...; size=...")
        return _verdict(g, base, True, "") | {"parsed": got, "model_flow": reflow(got["team"], got["size"]),
                                               "agrees": got["team"] == kw["team"] and got["size"] == kw["size"]}

    return out | _spawn(work)


@app.post("/api/reply/{rid}")
def reply(rid: str, body: Scn, request: Request) -> dict:
    p = engine.plan(_scn(body.scenarios))
    item = next((i for i in p["items"] if i["id"] == rid), None)
    if not item:
        raise HTTPException(404, "unknown request")
    if item["status"] != "deferred":
        raise HTTPException(409, "request is committed; replies are for deferred items")
    budget = next(b for b in p["budgets"] if b["team"] == item["team"])
    visitor = _visitor(request)
    facts = draft.reply_facts(item, budget)

    def work():
        g, base = _model_call(*draft.reply_prompt(item, budget), visitor, 60)
        return (base if g is None else _verdict(g, base, *draft.verify_reply(g["text"], item, budget))) | {"facts": facts}

    return {"facts": facts} | _spawn(work)


@app.post("/api/board")
def board(body: Scn, request: Request) -> dict:
    p = engine.plan(_scn(body.scenarios))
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
