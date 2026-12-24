from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, delivery, llm

app = FastAPI(title="Health plan release and delivery desk")
INDEX = Path(__file__).parent / "static" / "index.html"


class Plan(BaseModel):
    owners: dict[str, str] = Field(default_factory=dict, max_length=20)
    deferred: dict[str, int] = Field(default_factory=dict, max_length=20)


class Release(BaseModel):
    fixes: list[str] = Field(default_factory=list, max_length=10)
    onboard: bool = False
    approver: str = Field(default="", max_length=60)


class Update(Plan):
    client: str = Field(max_length=60)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(INDEX)


@app.post("/api/board")
def board(body: Plan) -> dict:
    return delivery.board(body.owners, body.deferred)


@app.post("/api/evals")
def evals(body: Release) -> dict:
    return agent.suite(set(body.fixes) & set(agent.FIXES), body.onboard)


@app.post("/api/ship")
def ship(body: Release) -> dict:
    result = agent.ship(set(body.fixes) & set(agent.FIXES), body.onboard, body.approver)
    if not result["shipped"]:
        raise HTTPException(409, "; ".join(result["blockers"]))
    return result


def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%B} {d.day}"


def facts_for(client: str, owners: dict[str, str], deferred: dict[str, int]) -> str:
    rows = [c for c in delivery.board(owners, deferred)["commitments"] if c["client"] == client]
    if not rows:
        raise HTTPException(404, "unknown client")
    lines = []
    for c in rows:
        state = f"forecast {_day(c['forecast'])} against a due date of {_day(c['due'])}"
        state += f", {c['days_late']} days late" if c["days_late"] else ", on track"
        lines.append(f"{c['what']}: {state}; owner {c['owner'] or 'not yet named'}." + (f" {c['deferred']} work items moved to a later release." if c["deferred"] else ""))
    return "\n".join(lines)


@app.post("/api/update")
def client_update(body: Update, request: Request) -> dict:
    facts = facts_for(body.client, body.owners, body.deferred)
    return llm.update(facts, request.client.host if request.client else "") | {"facts": facts}
