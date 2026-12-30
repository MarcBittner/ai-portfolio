"""HTTP surface. The server keeps nothing: every request carries the visitor's choices."""
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from . import core, data

app = FastAPI(title="Support workflow bench")


class Setup(BaseModel):
    answers: dict[str, Literal["safe", "risky"]] = Field(default_factory=dict)
    autosend: bool = True

    @field_validator("answers")
    @classmethod
    def known(cls, value):
        unknown = sorted(set(value) - set(core.GAP_KEYS))
        if unknown:
            raise ValueError(f"unknown question: {unknown[0][:40]}")
        return value


class Ticket(Setup):
    text: str = Field(min_length=1, max_length=2000)


class Send(Ticket):
    reviewer: str = Field(default="", max_length=60)
    reply: str = Field(default="", max_length=2000)


@app.get("/")
def page():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    return {"processes": data.PROCESSES, "samples": data.SAMPLES, "cases": len(data.CASES)}


@app.post("/api/run")
def run(ticket: Ticket):
    return core.run(ticket.text, ticket.answers, ticket.autosend)


@app.post("/api/send")
def send(body: Send):
    got = core.run(body.text, body.answers, body.autosend)
    if got["route"] == "send":
        return {"sent": got["draft"], "by": "automation"}
    if not body.reviewer.strip():
        raise HTTPException(403, "reviewer: a named person has to approve this reply")
    reply = body.reply.strip() or got["draft"]
    if not reply:
        raise HTTPException(422, "reply: there is no draft for this ticket, so write the reply")
    return {"sent": core.redact(reply)[0], "by": body.reviewer.strip()}


@app.post("/api/evaluate")
def evaluate(body: Setup):
    return core.evaluate(body.answers, body.autosend)


@app.post("/api/export")
def export(body: Setup):
    return core.export(body.answers, body.autosend)
