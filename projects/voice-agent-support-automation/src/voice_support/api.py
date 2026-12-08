"""FastAPI service: queue, ticket analysis, reply draft, recurring-work report, eval, try-your-own."""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, evaluate, measure, narrate, simulate
from .data import ACCOUNTS, BASE, SAMPLES, TICKETS
from .pipeline import ANALYSES, health

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="voice-support", version=__version__)


class Draft(BaseModel):
    use_model: bool = True


class Try(BaseModel):
    sample: str
    plan: str = "growth"
    encoding: str = "linear16"
    sample_rate: int | None = None
    language: str | None = "en"
    keepalive_s: int | None = None
    interim_results: bool = True
    endpointing_ms: int = Field(300, ge=0, le=5000)
    model: str = "general-v2"
    key_scopes: list[str] = Field(default_factory=lambda: ["stt"], max_length=6)
    observed_peak: int | None = Field(None, ge=0, le=500)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok", "version": __version__, "tickets": len(TICKETS)}


@app.get("/api/queue")
def queue() -> dict:
    rows = [{"id": t["id"], "account": ACCOUNTS[t["account"]]["name"], "text": t["text"],
             "category": ANALYSES[t["id"]]["classification"]["category"], "route": ANALYSES[t["id"]]["route"],
             "health": health(t["account"])} for t in TICKETS]
    return {"tickets": rows, "removed": measure.removed()}


@app.get("/api/tickets/{tid}")
def ticket(tid: str) -> dict:
    if tid not in ANALYSES:
        raise HTTPException(404, "unknown ticket")
    return ANALYSES[tid]


@app.post("/api/tickets/{tid}/draft")
def draft(tid: str, body: Draft, request: Request) -> dict:
    if tid not in ANALYSES:
        raise HTTPException(404, "unknown ticket")
    return narrate.draft(ANALYSES[tid], body.use_model, _visitor(request))


@app.get("/api/recurring")
def recurring() -> dict:
    return measure.recurring()


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.run()


@app.get("/api/samples")
def samples() -> dict:
    return {"samples": SAMPLES, "defaults": BASE}


@app.post("/api/try")
def try_own(body: Try) -> dict:
    if body.sample not in SAMPLES:
        raise HTTPException(422, "unknown sample")
    if body.plan not in ("starter", "growth", "scale"):
        raise HTTPException(422, "unknown plan")
    req = body.model_dump(exclude={"sample", "plan"})
    req["endpoint"] = "stream"
    req["client_max_concurrency"] = None
    return simulate.diagnose_and_fix(req, body.sample, body.plan)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
