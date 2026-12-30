from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import core, data

app = FastAPI(title="Seller question desk", docs_url=None, redoc_url=None, openapi_url=None)
Role = Literal["smb", "strategic", "manager"]
Model = Literal["small", "medium", "large"]
AccountId = Literal["fernway", "pinelock", "copperline", "vantor", "oakmere", "brightwell"]


class Ask(BaseModel):
    role: Role
    account: AccountId
    question: str = Field(min_length=3, max_length=200)
    model: Model = "medium"
    size: int = Field(40, ge=10, le=80)
    top_k: int = Field(3, ge=1, le=4)


class Approve(Ask):
    proposal_id: str = Field(max_length=32)


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    return {
        "roles": {k: v["label"] for k, v in data.ROLES.items()},
        "accounts": [{"id": a[0], "name": a[1], "segment": a[2]} for a in data.ACCOUNTS],
        "models": data.MODELS,
        "questions": ["When does this account renew?", "What concerns did they raise?", "Log a follow-up task on their main concern", "What is our discount floor?", "Is anyone unhappy there?"],
        "eval": core.evaluate(),
        "targets": core.targets(),
    }


@app.post("/api/ask")
def ask(body: Ask):
    return core.ask(**body.model_dump())


@app.post("/api/approve")
def approve(body: Approve):
    done = core.approve(body.role, body.account, body.question, body.proposal_id, body.size, body.top_k)
    if not done:
        raise HTTPException(409, "proposal_id: it does not match what this role, account and question give now")
    return done


@app.get("/api/budget")
def budget(users: int = Query(2500, ge=1, le=100000), per_day: float = Query(4, ge=0.1, le=100), envelope: float = Query(75, ge=1, le=10_000_000), model: Model = "medium", size: int = Query(40, ge=10, le=80), top_k: int = Query(3, ge=1, le=4)):
    return core.budget(users, per_day, envelope, model, size, top_k)
