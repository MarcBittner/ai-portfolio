from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import engine, evaluate, gate, world

app = FastAPI(title="agent-kill-chain-prover")
PAGE = (Path(__file__).parent / "static" / "index.html").read_text()


class Gate(BaseModel):
    controls: list[str] = Field(default_factory=list, max_length=10)


class Prove(BaseModel):
    lead: str
    controls: list[str] = Field(default_factory=list, max_length=10)
    payload: str | None = Field(default=None, max_length=1200)
    use_model: bool = False


def known(lead: str) -> str:
    if lead not in world.LEADS:
        raise HTTPException(404, "unknown lead")
    return lead


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return PAGE


@app.get("/api/leads")
def leads() -> dict:
    fields = ("title", "technique", "entry", "user_ask", "payload", "cover")
    items = [{"id": k, **{f: v[f] for f in fields}, "owasp": world.TAXONOMY[k][0], "atlas": world.TAXONOMY[k][1]} for k, v in world.LEADS.items()]
    return {"leads": items,
            "controls": world.CONTROLS}


@app.post("/api/prove")
def prove(body: Prove, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or "local"
    return engine.prove(known(body.lead), set(body.controls) & set(world.CONTROLS), body.payload, body.use_model, visitor)


@app.get("/api/cuts/{lead}")
def cuts(lead: str) -> list[dict]:
    return engine.cuts(known(lead))


@app.get("/api/card/{lead}")
def card(lead: str) -> dict:
    return engine.technique_card(known(lead))


@app.get("/api/eval")
def get_eval() -> dict:
    return evaluate.run()


@app.post("/api/gate")
def run_gate(body: Gate) -> dict:
    return gate.run(set(body.controls))
