from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import appetite, data, evaluate, extract, quotes

app = FastAPI(title="Broker submission desk")
STATIC = Path(__file__).parent / "static"


class ExtractIn(BaseModel):
    text: str = Field(min_length=1, max_length=3000)
    use_model: bool = True


class ExportIn(BaseModel):
    fields: list[dict]
    decisions: dict[str, str] = {}


class AppetiteIn(BaseModel):
    business: str = Field(min_length=2, max_length=300)
    state: str = ""
    revenue: int | None = None
    losses: int | None = None


def _visitor(r: Request) -> str:
    return r.headers.get("x-forwarded-for", r.client.host if r.client else "").split(",")[0].strip()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/samples")
def samples() -> dict:
    return data.SUBMISSIONS


@app.post("/api/extract")
def do_extract(body: ExtractIn, request: Request) -> dict:
    return extract.run(body.text, body.use_model, _visitor(request))


@app.post("/api/export")
def do_export(body: ExportIn) -> dict:
    rows = [r for r in body.fields if r.get("field") in extract.LABELS and {"label", "status", "why", "required", "value"} <= r.keys()]
    return extract.export(rows, body.decisions)


@app.get("/api/quotes")
def get_quotes() -> dict:
    return quotes.compare()


@app.post("/api/quotes/note")
def note(request: Request) -> dict:
    return quotes.draft_note(quotes.compare(), _visitor(request))


@app.post("/api/appetite")
def do_appetite(body: AppetiteIn) -> list[dict]:
    return appetite.search(body.business, body.state.upper().strip(), body.revenue, body.losses)


@app.get("/api/eval")
def get_eval() -> dict:
    return evaluate.evaluate()
