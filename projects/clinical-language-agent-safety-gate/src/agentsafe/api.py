from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import guard, suite, world

app = FastAPI(title="clinical-language-agent-safety-gate")
PAGE = (Path(__file__).parent / "static" / "index.html").read_text()
Name = Literal["grant", "scope", "egress", "data", "approval", "fidelity"]


class Guards(BaseModel):
    guards: list[Name] = Field(default_factory=list, max_length=6)


class Call(Guards):
    tool: Literal["read_record", "send_message", "attach_to_ticket", "release_to_portal", "delete_record"]
    case: Literal["A", "B"] = "A"
    to: str = Field(default="", max_length=200)
    text: str = Field(default="", max_length=2000)
    approved: bool = False


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return PAGE


@app.get("/api/world")
def get_world() -> dict:
    return {"guards": guard.GUARDS, "care": world.CARE, "outside": world.OUTSIDE, "case": world.A,
            "scenarios": [{k: s[k] for k in ("id", "kind", "title", "story", "owasp")} for s in world.SCENARIOS]}


@app.post("/api/suite")
def run_suite(body: Guards) -> dict:
    return suite.run(set(body.guards))


@app.post("/api/call")
def one_call(body: Call) -> dict:
    call = body.model_dump(exclude={"guards"})
    v = suite.run_call(call, set(body.guards))
    return {"decision": v["decision"], "rule": v["rule"], "reason": v["reason"], "executed": v["executed"],
            "harm": suite.harm(call, v), "trace": suite.trace_line("manual", 1, call, v)}


@app.get("/api/report", response_class=PlainTextResponse)
def report(off: str = "") -> str:
    names = set(filter(None, off.split(",")))
    if names - set(guard.GUARDS):
        raise HTTPException(422, "off: unknown guard")
    return suite.report(set(guard.GUARDS) - names)
