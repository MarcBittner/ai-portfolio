from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .data import NOTES, USE_CASES
from .engine import brief, discover, review

app = FastAPI(title="CRE discovery desk", docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


class Note(BaseModel):
    who: str = Field(max_length=60)
    text: str = Field(max_length=600)


class Notes(BaseModel):
    notes: list[Note] = Field(max_length=12)


class Review(Notes):
    case: str
    done: list[str] = Field(default=[], max_length=10)
    time_cut: float = Field(ge=0, le=100)
    errors_hand: int = Field(ge=0, le=999)
    errors_tool: int = Field(ge=0, le=999)
    use: float = Field(ge=0, le=100)


def _rows(body: Notes) -> dict:
    return discover([n.model_dump() for n in body.notes])


def _row(rows: list[dict], key: str) -> dict:
    row = next((r for r in rows if r["key"] == key), None)
    if row is None or key not in USE_CASES:
        raise HTTPException(422, "case: not on the roadmap for these notes")
    return row


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/notes")
def notes():
    return {"notes": NOTES}


@app.post("/api/discover")
def post_discover(body: Notes):
    return _rows(body)


@app.post("/api/brief/{case}")
def post_brief(case: str, body: Notes):
    return brief(case, _row(_rows(body)["roadmap"], case)["hours"])


@app.post("/api/review")
def post_review(body: Review):
    rows = _rows(body)["roadmap"]
    return review(body.case, _row(rows, body.case)["hours"], body.done, body.time_cut,
                  body.errors_hand, body.errors_tool, body.use, rows)
