from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import engine
from .tenant import PEOPLE, QUESTIONS

WEB = Path(__file__).parent / "web"
app = FastAPI(title="Copilot oversharing check")


class Plan(BaseModel):
    fixes: list[str] = Field(default_factory=list, max_length=100)


class Ask(Plan):
    person: str = Field(max_length=40)
    question: str = Field(min_length=1, max_length=200)


def _run(call, *args):
    try:
        return call(*args)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/options")
def options():
    return {"people": [{"id": k, "name": p["name"], "role": p["role"]} for k, p in PEOPLE.items()],
            "questions": QUESTIONS}


@app.post("/api/ask")
def ask(body: Ask):
    return _run(engine.ask, body.person, body.question, body.fixes)


@app.post("/api/audit")
def audit(body: Plan):
    return _run(engine.audit, body.fixes)


@app.post("/api/script", response_class=PlainTextResponse)
def script(body: Plan):
    return _run(engine.script, body.fixes)
