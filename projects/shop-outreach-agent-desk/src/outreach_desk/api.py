from datetime import date
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, clean, decide

app = FastAPI(title="Shop outreach agent desk", version="1")
STATIC = Path(__file__).parent / "static"
TODAY = date(2026, 1, 15)


class Turn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    state: dict = {}


class Raw(BaseModel):
    csv: str = Field(max_length=20000)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/v1/agent/reply")
def agent_reply(t: Turn):
    return agent.reply(t.text, t.state)


@app.get("/api/v1/customers")
def customers():
    return decide.CUSTOMERS


@app.post("/api/v1/decisions")
def decisions(s: decide.Settings):
    return {"today": TODAY.isoformat(), "decisions": decide.decide(decide.CUSTOMERS, s, TODAY)}


@app.get("/api/v1/sample-export")
def sample():
    return {"csv": clean.SAMPLE}


@app.post("/api/v1/clean")
def clean_export(r: Raw):
    return clean.clean(r.csv)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
