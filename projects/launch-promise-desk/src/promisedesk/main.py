import os
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import letter, notes

app = FastAPI(title="Launch promise desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
Name = Field(min_length=1, max_length=80)


class Option(BaseModel):
    id: str = Name
    name: str = Name


class Catalogue(BaseModel):
    markets: list[Option] = Field(min_length=1, max_length=40)
    languages: list[Option] = Field(min_length=1, max_length=40)
    systems: list[Option] = Field(max_length=120)


class Notes(BaseModel):
    text: str = Field(min_length=1, max_length=8000)
    asOf: date
    catalogue: Catalogue


class Need(BaseModel):
    kind: Literal["language", "system", "hosting", "channel"]
    name: str = Name
    nameRu: str | None = Field(default=None, max_length=80)


class Later(BaseModel):
    name: str = Name
    nameRu: str | None = Field(default=None, max_length=80)
    date: date | None


class Letter(BaseModel):
    language: Literal["en", "ru"]
    customer: str = Name
    verdict: Literal["safe", "tight", "late", "blocked"]
    asked: date
    date: date | None
    needs: list[Need] = Field(max_length=60)
    later: list[Later] = Field(max_length=60)
    others: list[str] = Field(max_length=40)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/read-notes")
def read_notes(body: Notes) -> dict:
    return notes.read(body.text, body.catalogue.model_dump(), body.asOf)


@app.post("/api/letter")
def write_letter(body: Letter) -> dict:
    return letter.write(body.model_dump(mode="json"))


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
