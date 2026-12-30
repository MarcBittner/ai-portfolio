from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, engine, pilot

app = FastAPI(title="Answer sign-off bench", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"


class Ask(BaseModel):
    question: str = Field(min_length=1, max_length=200)
    role: str = Field(default="finance", pattern="^(finance|west_rep|support)$")
    definitions: dict[str, str] = Field(default_factory=dict, max_length=10)


class Pilot(BaseModel):
    definitions: dict[str, str] = Field(default_factory=dict, max_length=10)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/meta")
def meta() -> dict:
    return {"terms": engine.TERMS, "roles": engine.ROLES,
            "counts": {"accounts": len(data.ACCOUNTS), "invoices": len(data.INVOICES), "tickets": len(data.TICKETS)}}


@app.post("/api/ask")
def post_ask(body: Ask) -> dict:
    return engine.ask(body.question, body.role, body.definitions)


@app.post("/api/pilot")
def post_pilot(body: Pilot) -> dict:
    return pilot.run(body.definitions)
