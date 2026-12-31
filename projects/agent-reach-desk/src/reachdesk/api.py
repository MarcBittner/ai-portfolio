from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field, model_validator

from . import core
from .records import AGENTS, PEOPLE

app = FastAPI(title="Agent reach desk")
STATIC = Path(__file__).parent / "static"


class Change(BaseModel):
    agent: str = Field(max_length=20)
    removed: list[str] = Field(default_factory=list, max_length=20)
    hold: bool = False
    short_lived: bool = False
    owner: str = Field(default="", max_length=40)

    @model_validator(mode="after")
    def known(self):
        if self.agent not in AGENTS:
            raise ValueError("agent: unknown agent")
        if set(self.removed) - {p["id"] for p in AGENTS[self.agent]["perms"]}:
            raise ValueError("removed: unknown permission for this agent")
        if self.owner and self.owner not in PEOPLE:
            raise ValueError("owner: unknown person")
        return self


class Approval(Change):
    approver: str = Field(default="", max_length=40)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/agents")
def agents():
    return {"agents": core.queue(), "people": PEOPLE}


@app.post("/api/review")
def review(body: Change):
    return core.review(body.agent, body.removed, body.hold, body.short_lived, body.owner)


@app.post("/api/approve")
def approve(body: Approval):
    change = (body.agent, body.removed, body.hold, body.short_lived, body.owner)
    reasons = core.review(*change)["reasons"]
    if body.approver not in PEOPLE:
        reasons.append("choose who approves")
    elif body.approver == body.owner:
        reasons.append("the owner cannot approve their own agent")
    if reasons:
        return JSONResponse({"reasons": reasons}, status_code=409)
    return PlainTextResponse(core.evidence(*change, body.approver))


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
