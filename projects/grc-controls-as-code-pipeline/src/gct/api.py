import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from gct import __version__, draft, engine, gateway
from gct.library import QUESTIONS, SCENARIOS, TESTS

STATIC = Path(__file__).parent / "static"
RUNS: dict[str, dict] = {}
JOBS: dict[str, dict] = {}
AUDIT: list[dict] = []
COUNTERS = {"runs": 0, "model_calls": 0, "drafts_rejected": 0, "waivers": 0}
_lock = threading.Lock()
MAX_KEPT = 60

app = FastAPI(title="grc-controls-as-code-pipeline", version=__version__)


class Start(BaseModel):
    scenario: str


class Waive(BaseModel):
    test: str
    resource: str
    reason: str = Field(min_length=8, max_length=200)
    days: int = Field(default=30, ge=1, le=90)
    reviewer: str = Field(default="Reviewer", max_length=40)


class Ask(BaseModel):
    question: str = Field(min_length=8, max_length=200)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _get(rid: str) -> dict:
    if rid not in RUNS:
        raise HTTPException(404, "unknown run")
    return RUNS[rid]


def _view(r: dict) -> dict:
    run = engine.evaluate(r["scenario"], r["waivers"])
    return {"id": r["id"], **run, "waivers": r["waivers"], "findings": engine.failing_findings(run),
            "drafts": r["drafts"]}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "tests": len(TESTS)}


@app.get("/api/state")
def state() -> dict:
    return {"as_of": engine.AS_OF.isoformat(), "gateway": bool(gateway.URL), "questions": QUESTIONS,
            "scenarios": [{k: s[k] for k in ("id", "title", "blurb", "profile")} | {"resources": len(s["resources"])} for s in SCENARIOS],
            "tests": [{k: t[k] for k in ("id", "title", "type", "sev", "owner", "maps")} | {"profile": t["profile"]} for t in TESTS]}


@app.post("/api/run")
def start_run(body: Start) -> dict:
    if body.scenario not in engine.SCENARIO:
        raise HTTPException(404, "unknown scenario")
    r = {"id": uuid.uuid4().hex[:10], "scenario": body.scenario, "waivers": [], "drafts": {}}
    with _lock:
        RUNS[r["id"]] = r
        while len(RUNS) > MAX_KEPT:
            RUNS.pop(next(iter(RUNS)))
        COUNTERS["runs"] += 1
    return _view(r)


@app.get("/api/run/{rid}")
def get_run(rid: str) -> dict:
    return _view(_get(rid))


@app.post("/api/run/{rid}/waive")
def waive(rid: str, body: Waive) -> dict:
    r = _get(rid)
    v = _view(r)
    if not any(f["test"] == body.test and f["resource"] == body.resource for f in v["findings"]):
        raise HTTPException(404, "no failing result for that test and resource")
    w = engine.new_waiver(body.test, body.resource, body.reason.strip(), body.days, body.reviewer.strip() or "Reviewer")
    r["waivers"] = [x for x in r["waivers"] if (x["test"], x["resource"]) != (body.test, body.resource)] + [w]
    with _lock:
        COUNTERS["waivers"] += 1
        AUDIT.append({"ts": int(time.time()), "run": rid, **w})
        del AUDIT[:-200]
    return _view(r)


def _model_call(system: str, prompt: str, visitor: str) -> tuple[dict | None, dict]:
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=60)
    except RuntimeError as e:
        return None, {"state": "done", "ok": False, "note": f"Model not used: {e}. The plain text from the test results stands."}
    with _lock:
        COUNTERS["model_calls"] += 1
    meta = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        return None, {"state": "done", "ok": False, "model": meta,
                      "note": "The gateway answered from its offline tier (no language model). The plain text from the test results stands."}
    return g, {"state": "done", "model": meta}


def _finish(g: dict, base: dict, ok: bool, why: str) -> dict:
    if not ok:
        with _lock:
            COUNTERS["drafts_rejected"] += 1
    return base | {"ok": ok, "text": g["text"], "check": why,
                   "note": "" if ok else f"Draft rejected by the check: {why}. The plain text from the test results stands."}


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


@app.post("/api/run/{rid}/draft/{test}/{resource}")
def start_fix_draft(rid: str, test: str, resource: str, request: Request) -> dict:
    r = _get(rid)
    f = next((x for x in _view(r)["findings"] if x["test"] == test and x["resource"] == resource), None)
    if not f:
        raise HTTPException(404, "no failing result for that test and resource")
    visitor = _visitor(request)

    def work():
        system, prompt = draft.fix_prompt(f)
        g, base = _model_call(system, prompt, visitor)
        if g is None:
            return base
        res = _finish(g, base, *draft.verify_fix(g["text"], f))
        if res["ok"]:
            r["drafts"][f"{test}/{resource}"] = res
        return res

    return _spawn(work)


@app.post("/api/run/{rid}/ask")
def ask(rid: str, body: Ask, request: Request) -> dict:
    run = _view(_get(rid))
    q = body.question.strip()
    plan = draft.question_plan(run, q)
    visitor = _visitor(request)
    if plan["kind"] != "evidence":
        return {"plan": plan, "job": None}

    def work():
        system, prompt = draft.question_prompt(plan, q)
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


@app.get("/api/selftest")
def selftest() -> dict:
    rows = _selftest()
    return {"rows": rows, "ok": all(r["ok"] for r in rows)}


@app.get("/api/audit")
def audit() -> list[dict]:
    return AUDIT[::-1]


@app.get("/api/metrics")
def metrics() -> dict:
    return COUNTERS | {"time": int(time.time())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
