import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from chartdesk import __version__, charts, draft, evaluate, gateway, verify
from chartdesk.summarize import SECTIONS, VERSIONS, summarize

STATIC = Path(__file__).parent / "static"
JOBS: dict[str, dict] = {}
ADDED: list[dict] = []  # doctor corrections, shared by visitors until the process restarts

app = FastAPI(title="chart-summary-citation-desk", version=__version__)


class ClaimIn(BaseModel):
    text: str = Field(min_length=1, max_length=200)
    cites: list[str] = Field(default_factory=list, max_length=4)
    section: str = Field(default="medications", max_length=20)


class WrongIn(BaseModel):
    patient: str
    section: str
    term: str


def _patient(pid: str) -> str:
    if pid not in charts.PATIENTS:
        raise HTTPException(404, "unknown patient")
    return pid


def _version(v: str) -> str:
    if v not in VERSIONS:
        raise HTTPException(422, "unknown version")
    return v


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _draft(job: str, pid: str, visitor: str) -> None:
    try:
        g = gateway.chat(*draft.build_prompt(pid), visitor, max_tokens=170)
    except RuntimeError as e:
        JOBS[job] = {"state": "done", "claims": [], "note": f"Model not used: {e}. The rule-built summary stands."}
        return
    out = {"state": "done", "tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        JOBS[job] = out | {"claims": [], "note": "The gateway answered without a language model; the rule-built summary stands."}
        return
    JOBS[job] = out | {"claims": [c | {"problems": verify.check(pid, c)} for c in draft.parse(g["text"])]}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "patients": len(charts.PATIENTS)}


@app.get("/api/patients")
def patients() -> list[dict]:
    return [{"id": k, "name": p["name"], "age": p["age"], "visit": p["visit"]} for k, p in charts.PATIENTS.items()]


@app.get("/api/chart/{pid}")
def chart(pid: str, version: str = "v2") -> dict:
    _patient(pid)
    claims = [c | {"problems": verify.check(pid, c)} for c in summarize(pid, _version(version))]
    return {"lines": charts.lines(pid), "claims": claims, "sections": SECTIONS, "versions": VERSIONS}


@app.post("/api/check/{pid}")
def check_claim(pid: str, body: ClaimIn) -> dict:
    _patient(pid)
    return {"problems": verify.check(pid, body.model_dump())}


@app.post("/api/draft/{pid}")
def start_draft(pid: str, request: Request) -> dict:
    _patient(pid)
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 50:
        JOBS.pop(next(iter(JOBS)))
    threading.Thread(target=_draft, args=(job, pid, _visitor(request)), daemon=True).start()
    return {"job": job}


@app.get("/api/job/{job}")
def job_state(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.post("/api/wrong")
def mark_wrong(body: WrongIn) -> dict:
    _patient(body.patient)
    said = {(c["section"], c["term"]) for v in VERSIONS for c in summarize(body.patient, v)}
    if (body.section, body.term) not in said:
        raise HTTPException(422, "not a claim in this summary")
    item = body.model_dump()
    if item not in ADDED:
        ADDED.append(item)
    return {"added": len(ADDED)}


@app.post("/api/reset")
def reset() -> dict:
    ADDED.clear()
    return {"added": 0}


@app.get("/api/gate")
def gate(candidate: str = "v2", production: str = "v1") -> dict:
    return evaluate.gate(_version(candidate), _version(production), ADDED) | {"added": ADDED}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
