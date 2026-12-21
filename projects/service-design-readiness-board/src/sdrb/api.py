from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from sdrb import __version__, brief, capacity, checks, ledger

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="service-design-readiness-board", version=__version__)


class FactsIn(BaseModel):
    facts: dict = Field(default_factory=dict)


class NoteIn(BaseModel):
    facts: dict = Field(default_factory=dict)
    label: str = Field(default="Design", max_length=160)
    model: bool = True


class CapacityIn(BaseModel):
    peak_rps: float
    write_share: float = 0.3
    node_rps: float = 120
    shard_write_rps: float = 400
    node_cost: float = 70
    shard_cost: float = 310
    growth: float = 1.0


class DecisionIn(BaseModel):
    decision: dict


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples():
    return {
        "samples": checks.SAMPLES,
        "layers": checks.LAYERS,
        "team": sorted(ledger.TEAM),
        "decision": ledger.SAMPLE,
        "axes": ledger.AXES,
    }


@app.post("/api/review")
def review(body: FactsIn):
    return checks.review(body.facts)


@app.post("/api/plan")
def plan(body: FactsIn):
    return checks.plan(body.facts)


@app.post("/api/note")
def note(body: NoteIn, x_visitor_id: str = Header(default="")):
    return brief.design_note(body.label, checks.review(body.facts), body.model, x_visitor_id)


@app.post("/api/capacity")
def capacity_model(body: CapacityIn):
    try:
        return capacity.model(**body.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/decision")
def decision(body: DecisionIn):
    errs = ledger.validate(body.decision, ledger.TEAM)
    if errs:
        return {"accepted": False, "errors": errs}
    return ledger.assess(body.decision)
