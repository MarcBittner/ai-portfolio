"""FastAPI service over the synthetic quarter. Nothing is stored."""

from pathlib import Path

from fastapi import FastAPI, Header, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from delivery_board import __version__, board, data, evalrun, intake, llm, note

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="agent-change-delivery-board", version=__version__)


class Triage(BaseModel):
    spec: str = Field(min_length=3, max_length=1500)
    model: bool = False


class Plan(BaseModel):
    reviewers: int = Field(1, ge=1, le=4)
    drop: list[str] = Field(default_factory=list, max_length=20)
    model: bool = False


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/board")
def get_board(reviewers: int = Query(1, ge=1, le=4), drop: str = ""):
    return {
        "as_of": data.AS_OF.isoformat(),
        "milestones": board.forecast(reviewers, frozenset(filter(None, drop.split(",")))),
        "held": board.blocked_releases(),
        "quality": board.quality(),
    }


@app.get("/api/samples")
def samples():
    return intake.SAMPLES


@app.post("/api/triage")
def triage(body: Triage, x_visitor_id: str = Header("")):
    floor = intake.code_triage(body.spec)
    result = {"source": "code", "result": intake.plain(body.spec)}
    if not body.model:
        return result
    try:
        parsed, tier, label = llm.ask(llm.triage_prompt(body.spec), x_visitor_id[:64], 120)
    except llm.GatewayUnavailable as e:
        return {**result, "note": f"No model answer ({e}). Code's tier stands."}
    return {"source": "model+code", "result": intake.merge(floor, parsed), "tier": tier, "label": label}


@app.post("/api/note")
def status_note(body: Plan, x_visitor_id: str = Header("")):
    milestones = board.forecast(body.reviewers, frozenset(body.drop))
    rules = note.rules_note(milestones, board.blocked_releases())
    result = {"source": "code", "note": rules}
    if not body.model:
        return result
    try:
        parsed, tier, label = llm.ask(llm.note_prompt(rules), x_visitor_id[:64], 500)
    except llm.GatewayUnavailable as e:
        return {**result, "why": f"No model answer ({e}). This is the code-written note."}
    reworded, problems = note.validate(parsed, rules, milestones)
    if reworded is None:
        return {**result, "why": "The model's rewording failed the checks, so the code-written note is shown.", "rejected": problems, "tier": tier, "label": label}
    return {"source": "model", "note": reworded, "why": "Every number, date and risk matched.", "tier": tier, "label": label}


@app.get("/api/attacks")
def attacks():
    milestones = board.forecast()
    return {"cases": note.attacks(note.rules_note(milestones, board.blocked_releases()), milestones)}


@app.get("/api/eval")
def run_eval():
    return evalrun.run()
