from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import engine, note
from .detections import DETECTIONS, run_tests
from .world import EVENTS

app = FastAPI(title="health-cloud-intrusion-desk")
STATIC = Path(__file__).parent / "static"


class Replay(BaseModel):
    guardrails: list[str] = []


class NoteReq(BaseModel):
    simulate_bad: bool = False


class Contain(BaseModel):
    action: str
    approver: str = ""


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    tests = {t["id"]: t for t in run_tests()}
    return {
        "events": len(EVENTS),
        "incident": engine.incident(),
        "detections": [{"id": d.id, "title": d.title, "severity": d.severity, "technique": d.technique, "surface": d.surface, "misses": d.misses, "tests": tests[d.id]} for d in DETECTIONS],
        "guardrails": [{"id": k, **{f: v[f] for f in ("title", "kind", "policy", "cost")}} for k, v in engine.GUARDRAILS.items()],
        "containment": engine.CONTAINMENT,
    }


@app.post("/api/replay")
def replay(body: Replay):
    return engine.replay(set(body.guardrails))


@app.post("/api/note")
def write_note(body: NoteReq, request: Request):
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return note.draft(engine.incident(), body.simulate_bad, visitor)


@app.post("/api/contain")
def contain(body: Contain):
    """Stateless on purpose: visitors never see each other's approvals."""
    step = next((c for c in engine.CONTAINMENT if c["id"] == body.action), None)
    if not step:
        raise HTTPException(404, "unknown action")
    if body.approver != "incident-commander":
        raise HTTPException(403, "Refused: the incident commander has to approve this.")
    return {"applied": step["id"], "message": f"Simulated: {step['title']}. Closes: {step['closes']}."}
