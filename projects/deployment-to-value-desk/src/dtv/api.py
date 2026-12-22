from pathlib import Path

from fastapi import FastAPI, Header
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import engine, review

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="deployment-to-value-desk")


class State(BaseModel):
    choices: dict[str, str] = Field(default_factory=dict, max_length=10)
    met: list[str] = Field(default_factory=list, max_length=20)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/view")
def view(state: State) -> dict:
    return engine.view(state.choices, set(state.met))


@app.post("/api/review")
def write_review(state: State, x_visitor_id: str = Header("", max_length=80)) -> dict:
    return review.draft(engine.view(state.choices, set(state.met)), x_visitor_id)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
