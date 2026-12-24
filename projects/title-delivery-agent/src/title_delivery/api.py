from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .planners import PLANNERS
from .service import DESK, evaluate

app = FastAPI(title="Title delivery agent")
INDEX = Path(__file__).parent / "static" / "index.html"


class Event(BaseModel):
    event_id: str = Field(min_length=1, max_length=40)
    title_id: str = Field(max_length=10)
    kind: str = Field(max_length=40)
    detail: str = Field(max_length=200)


class Decision(BaseModel):
    answer: str = Field(pattern="^(approve|reject)$")


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/board")
def board():
    return DESK.board()


@app.post("/api/events")
def events(event: Event):
    try:
        return DESK.ingest(event.model_dump())
    except KeyError:
        raise HTTPException(404, "unknown title") from None
    except OverflowError as e:
        raise HTTPException(409, str(e)) from None


@app.post("/api/runs/{event_id}/decision")
def decision(event_id: str, body: Decision):
    try:
        return DESK.decide(event_id, body.answer)
    except KeyError:
        raise HTTPException(404, "unknown run") from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None


@app.get("/api/evaluate/{planner}")
def run_evaluation(planner: str):
    if planner not in PLANNERS:
        raise HTTPException(404, "unknown planner")
    return evaluate(planner)


@app.post("/api/reset")
def reset():
    DESK.reset()
    return {"status": "reset"}
