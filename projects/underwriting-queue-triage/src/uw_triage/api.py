from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, gate, note, rules

app = FastAPI(title="Underwriting queue triage")
STATIC = Path(__file__).parent / "static"


class DecideIn(BaseModel):
    action: str = Field(pattern="^(quote|need info|refer|decline)$")
    underwriter: str = Field(default="demo underwriter", max_length=60)
    reason: str = Field(default="", max_length=300)


def _result(sid: str) -> dict:
    sub = rules.by_id(sid)
    if sub is None:
        raise HTTPException(404, "unknown submission")
    return rules.assess(sub)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/queue")
def get_queue() -> dict:
    return {"rows": rules.queue(), "guidelines": data.GUIDELINES}


@app.post("/api/submissions/{sid}/note")
def get_note(sid: str, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    return note.write(_result(sid), visitor)


@app.post("/api/submissions/{sid}/decide")
def decide(sid: str, body: DecideIn) -> dict:
    r = _result(sid)
    looser = rules.RANK[body.action] < rules.RANK[r["decision"]]
    if looser and len(body.reason.strip()) < 15:
        return {"recorded": False, "message": f"The agent says {r['decision']}. Choosing {body.action} loosens that, so write a reason (15 characters or more)."}
    entry = f"{body.underwriter} chose {body.action} on {sid}; agent said {r['decision']}"
    if looser:
        entry += f"; override reason: {body.reason.strip()}"
    return {"recorded": True, "message": entry}


@app.get("/api/versions")
def versions() -> dict:
    return {k: v for k, v in rules.VERSIONS.items() if k != "current"}


@app.get("/api/gate/{version}")
def get_gate(version: str) -> dict:
    if version not in rules.VERSIONS:
        raise HTTPException(404, "unknown version")
    return gate.run(version)
