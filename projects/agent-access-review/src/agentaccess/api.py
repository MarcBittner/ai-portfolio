from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import policy, samples
from . import review as reviewer

app = FastAPI(title="Agent Access Review", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"
LIMIT = 20_000


class Setup(BaseModel):
    settings: str = Field("", max_length=LIMIT)
    mcp: str = Field("", max_length=LIMIT)
    skill: str = Field("", max_length=LIMIT)


class Call(BaseModel):
    action: Literal["shell", "read", "write", "mcp"]
    target: str = Field(min_length=1, max_length=500)
    settings: str = Field("", max_length=LIMIT)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/samples")
def get_samples():
    return {"risky": {"settings": samples.SETTINGS, "mcp": samples.MCP, "skill": samples.SKILL},
            "fixed": {"settings": samples.FIXED_SETTINGS, "mcp": samples.FIXED_MCP, "skill": samples.FIXED_SKILL},
            "calls": samples.CALLS, "cedar": policy.cedar()}


@app.post("/api/review")
def post_review(setup: Setup):
    try:
        return reviewer.review(setup.settings, setup.mcp, setup.skill)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None


@app.post("/api/try")
def post_try(call: Call):
    try:
        settings = reviewer._json(call.settings, "settings.json")
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    return {"today": reviewer.agent_today(settings, call.action, call.target), "policy": policy.decide(call.action, call.target)}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
