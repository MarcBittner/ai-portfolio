import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from pram import __version__, evaluate, explain, gateway, monitor

STATIC = Path(__file__).parent / "static"
JOBS: dict[str, dict] = {}

app = FastAPI(title="patient-record-access-monitor", version=__version__)


class ReplayIn(BaseModel):
    controls: list[str] = Field(default_factory=list, max_length=3)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _narrate(job: str, a: dict, visitor: str) -> None:
    try:
        g = gateway.chat(*explain.build_prompt(a), visitor, max_tokens=110)
    except RuntimeError as e:
        JOBS[job] = {"state": "done", "used": False, "note": f"Model not used: {e}."}
        return
    out = {"state": "done", "tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        JOBS[job] = out | {"used": False, "note": "The gateway answered without a language model; the code-written text stands."}
        return
    ok, why = explain.verify(g["text"], a)
    JOBS[job] = out | {"used": ok, "text": g["text"], "check": why}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "cases": monitor.summary()["cases"]}


@app.get("/api/alerts")
def alerts() -> dict:
    cases = [a | {"explanation": explain.code_explain(a)} for a in monitor.alerts()]
    return {"summary": monitor.summary(), "cases": cases, "cleared": monitor.cleared(), "controls": monitor.CONTROLS}


@app.post("/api/explain/{case}")
def explain_case(case: str, request: Request) -> dict:
    a = next((x for x in monitor.alerts() if x["id"] == case), None)
    if a is None:
        raise HTTPException(404, "unknown case")
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 50:
        JOBS.pop(next(iter(JOBS)))
    threading.Thread(target=_narrate, args=(job, a, _visitor(request)), daemon=True).start()
    return {"job": job}


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.post("/api/replay")
def replay(body: ReplayIn) -> dict:
    if set(body.controls) - set(monitor.CONTROLS):
        raise HTTPException(422, "unknown control")
    return monitor.replay(set(body.controls))


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.evaluate()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
