import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import ai, evaluate, lineage, queue

app = FastAPI(title="instrument-burst-lineage-queue")
PAGE = Path(__file__).parent / "static" / "index.html"
# A simulation is CPU-bound; the host is small, so only two run at once.
SIM_SLOTS = threading.BoundedSemaphore(2)
AUDIT = lineage.Audit()
AUDIT_LOCK = threading.Lock()


class BurstIn(BaseModel):
    burst: int = Field(1200, ge=100, le=2000)
    consumers: int = Field(8, ge=4, le=32)
    ack_after_write: bool = True
    idempotent: bool = True
    separate_lanes: bool = True
    dead_letter: bool = True


class AskIn(BaseModel):
    user: str = Field(max_length=40)
    sample: str = Field(max_length=10)
    question: str = Field(min_length=1, max_length=300)
    use_model: bool = True


class Findings(BaseModel):
    settings: BurstIn


def visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip()


def simulate(settings: BurstIn) -> dict:
    if not SIM_SLOTS.acquire(timeout=30):
        raise HTTPException(503, "busy, try again")
    try:
        s = settings.model_dump()
        result = queue.run(**s)
        return {"result": result, "findings": queue.diagnose(result, s)}
    finally:
        SIM_SLOTS.release()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.post("/api/burst")
def burst(body: BurstIn):
    return simulate(body)


@app.post("/api/note")
def note(body: Findings, request: Request):
    return ai.incident_note(simulate(body.settings)["findings"], visitor(request))


@app.post("/api/ask")
def ask(body: AskIn, request: Request):
    records = lineage.trace(body.sample, body.user)
    with AUDIT_LOCK:
        AUDIT.add(body.user, body.sample, [r["id"] for r in records])
    reply = ai.answer(body.question, records, visitor(request), body.use_model)
    return {"records": records, **reply}


@app.get("/api/audit")
def audit():
    with AUDIT_LOCK:
        return {"rows": AUDIT.rows[-8:], "intact": AUDIT.verify()}


@app.post("/api/audit/tamper")
def tamper():
    """Edits a copy of the log, never the real one."""
    with AUDIT_LOCK:
        if not AUDIT.rows:
            raise HTTPException(409, "ask a question first")
        copy = [dict(r) for r in AUDIT.rows]
        copy[-1]["user"] = "someone else"
        return {"edited": "user on the latest entry", "intact": AUDIT.verify(copy)}


@app.get("/api/eval")
def eval_report():
    return evaluate.run()
