from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import engine
from .data import CASES, LIVE, SNAPSHOT

app = FastAPI(title="Member bot release desk", docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"
Member = Literal["M-101", "M-102", "M-103", "M-104"]
Intent = Literal["emergency", "dispute", "cancel", "payout_date", "documents", "denial", "how_to", "balance",
                 "claim_status", "unknown"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Config(Strict):
    source: Literal["help", "snapshot", "live"]
    pick: Literal["first", "asked"]
    missing: Literal["guess", "handoff"]
    handoff: list[Intent] = Field(max_length=10)
    keywords: dict[Intent, str] = Field(max_length=10)
    templates: dict[Intent, str] = Field(max_length=10)

    def full(self):
        d = self.model_dump()
        d["keywords"] = {k: v[:300] for k, v in d["keywords"].items()}
        d["templates"] = {**engine.TEMPLATES, **{k: v[:300] for k, v in d["templates"].items()}}
        return d


class Ask(Strict):
    member: Member
    question: str = Field(min_length=1, max_length=300)
    config: Config


class Case(Strict):
    id: str = Field(max_length=8)
    member: Member
    question: str = Field(min_length=1, max_length=300)
    intent: Intent
    outcome: Literal["answer", "handoff"]
    must: list[str] = Field(default=[], max_length=5)
    never: list[str] = Field(default=[], max_length=5)


class Run(Strict):
    config: Config
    extra: list[Case] = Field(default=[], max_length=20)


@app.exception_handler(RequestValidationError)
async def invalid(_, exc):
    e = exc.errors()[0]
    field = ".".join(str(p) for p in e["loc"][1:]) or "body"
    return JSONResponse({"error": f"{field}: {e['msg']}"}, status_code=422)


@app.get("/")
def page():
    return FileResponse(PAGE, headers={"Cache-Control": "no-cache"})


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    return {"presets": engine.PRESETS, "intents": engine.INTENTS, "cases": CASES,
            "members": {k: {"name": v["name"], "pet": v["pet"], "plan": v["plan"]} for k, v in LIVE.items()}}


@app.get("/api/members/{member}")
def member_data(member: Member, source: Literal["live", "snapshot"] = "live"):
    return (LIVE if source == "live" else SNAPSHOT)[member]


@app.post("/api/ask")
def ask(body: Ask):
    return engine.answer(body.member, body.question, body.config.full())


@app.post("/api/run")
def run(body: Run):
    return engine.run(body.config.full(), [c.model_dump() for c in body.extra])
