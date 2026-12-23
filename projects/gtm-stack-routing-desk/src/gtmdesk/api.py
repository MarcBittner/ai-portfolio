import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, routing, stack

app = FastAPI(title="GTM stack and routing desk")
WEB = Path(os.environ.get("WEB_DIST", "web/dist"))


class StackIn(BaseModel):
    overrides: dict[str, str] = {}


class AskIn(StackIn):
    question: str = Field(min_length=3, max_length=300)
    rules: routing.Rules = routing.Rules()


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/api/stack")
def post_stack(body: StackIn) -> dict:
    return stack.audit(body.overrides)


@app.post("/api/routing")
def post_routing(rules: routing.Rules) -> dict:
    return {**routing.run(rules), "sop": routing.sop(rules)}


@app.post("/api/skill", response_class=PlainTextResponse)
def post_skill(rules: routing.Rules) -> str:
    return routing.skill(rules)


@app.post("/api/ask")
def post_ask(body: AskIn, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return ai.answer(body.question, stack.audit(body.overrides), routing.run(body.rules), visitor)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
