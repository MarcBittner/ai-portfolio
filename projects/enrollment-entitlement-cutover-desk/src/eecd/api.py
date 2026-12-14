import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from eecd import __version__, estate, evaluation, gateway, narrate, parity, plan

STATIC = Path(__file__).parent / "static"
COUNTERS = {"parity_runs": 0, "plans": 0, "model_calls": 0, "narrations_rejected": 0}
JOBS: dict[str, dict] = {}
_lock = threading.Lock()

app = FastAPI(title="enrollment-entitlement-cutover-desk", version=__version__)


class NarrateIn(BaseModel):
    engineers: int = 6
    freeze_start: int = 4
    freeze_end: int = 7


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _run_narration(job: str, facts: dict, visitor: str) -> None:
    try:
        g = gateway.chat(*narrate.build_prompt(facts), visitor, max_tokens=110)
    except RuntimeError as e:
        JOBS[job] = {"state": "done", "used": False, "note": f"Model not used: {e}."}
        return
    with _lock:
        COUNTERS["model_calls"] += 1
    out = {"state": "done", "tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        JOBS[job] = out | {"used": False, "note": "The gateway answered from its offline tier (no language model); the code-written note is kept."}
        return
    ok, why = narrate.verify(g["text"], facts)
    if not ok:
        with _lock:
            COUNTERS["narrations_rejected"] += 1
    JOBS[job] = out | {"used": ok, "text": g["text"], "check": why, "rejected": not ok}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "records": parity.compare()["total"]}


@app.get("/api/state")
def state() -> dict:
    return {"as_of": estate.AS_OF, "gateway": bool(gateway.URL),
            "students": [{"id": k, "name": v} for k, v in estate.NAMES.items()],
            "components": {k: v["title"] for k, v in plan.COMPONENTS.items()}}


@app.get("/api/parity")
def parity_report() -> dict:
    with _lock:
        COUNTERS["parity_runs"] += 1
    return parity.compare()


@app.get("/api/student/{student}")
def student(student: str) -> dict:
    if student not in estate.NAMES:
        raise HTTPException(404, "unknown student")
    return parity.explain(student)


@app.get("/api/plan")
def plan_run(engineers: int = 6, freeze_start: int = 4, freeze_end: int = 7) -> dict:
    with _lock:
        COUNTERS["plans"] += 1
    return plan.plan(parity.compare(), engineers, freeze_start, freeze_end)


@app.post("/api/narrate")
def narrate_run(body: NarrateIn, request: Request) -> dict:
    rep = parity.compare()
    facts = narrate.facts_for(rep, plan.plan(rep, body.engineers, body.freeze_start, body.freeze_end))
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 50:
        JOBS.pop(next(iter(JOBS)))
    threading.Thread(target=_run_narration, args=(job, facts, _visitor(request)), daemon=True).start()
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
    return COUNTERS | {"time": int(time.time())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
