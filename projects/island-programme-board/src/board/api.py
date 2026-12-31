"""Stateless API: every answer is computed from the request, so visitors never see each other's choices."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field, field_validator

from board import engine

app = FastAPI(title="Island programme board", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"
IDS = [c["id"] for c in engine.COUNTRIES] + ["new"]


class NewCountry(BaseModel):
    start: date = Field(ge=date(2027, 1, 1), le=date(2029, 12, 31))
    records_m: float = Field(ge=0.1, le=5)
    value: int = Field(ge=500_000, le=20_000_000)


class Choices(BaseModel):
    slips: dict[str, dict[str, int]] = {}
    actions: dict[str, list[str]] = {}
    new_country: NewCountry | None = None

    @field_validator("slips", "actions")
    @classmethod
    def known(cls, value: dict, info) -> dict:
        for country, chosen in value.items():
            if country not in IDS:
                raise ValueError(f"{info.field_name}: no country '{country}'")
            for key in chosen:
                if key not in (engine.TASKS if info.field_name == "slips" else engine.OPTIONS):
                    raise ValueError(f"{info.field_name}: unknown id '{key}'")
                if info.field_name == "slips" and not 0 <= chosen[key] <= engine.MAX_SLIP:
                    raise ValueError(f"slips: weeks must be 0 to {engine.MAX_SLIP}")
        return value


def _plan(q: Choices) -> dict:
    return engine.portfolio(q.slips, q.actions, q.new_country.model_dump() if q.new_country else None)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/portfolio")
def portfolio(q: Choices) -> dict:
    return _plan(q)


@app.post("/api/note", response_class=PlainTextResponse)
def note(q: Choices) -> str:
    return engine.note(_plan(q))


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
