from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evaluate, plan
from .answer import answer
from .forum import PEOPLE, PRIVATE, PUBLIC
from .workspace import reset, workspace

app = FastAPI(title="community-answer-finder")
PAGE = Path(__file__).parent / "static" / "index.html"
Visitor = Header(default="anon", alias="x-visitor-id", max_length=64)


class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=300)
    mode: Literal["hybrid", "keyword", "semantic"] = "hybrid"
    viewer: Literal["member", "advisor"] = "member"
    use_model: bool = True


class SlackEvent(BaseModel):
    event_id: str = Field(min_length=1, max_length=64)
    channel: str = Field(max_length=40)
    text: str = Field(min_length=2, max_length=400)


class Approval(BaseModel):
    item_id: str = Field(max_length=40)
    text: str = Field(min_length=5, max_length=600)


class Polish(BaseModel):
    item_id: str = Field(max_length=40)


@app.get("/")
def home():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/community")
def community(visitor: str = Visitor):
    ws = workspace(visitor)
    return {"people": PEOPLE, "threads": len(ws.index.vectors),
            "messages": len(ws.index.messages), "channels": list(PUBLIC)}


@app.post("/api/ask")
def ask(body: Ask, visitor: str = Visitor):
    ws = workspace(visitor)
    channels = PUBLIC + PRIVATE if body.viewer == "advisor" else PUBLIC
    with ws.lock:
        if body.mode != "hybrid":
            return {"status": "search_only", "hits": ws.index.search(
                body.question, body.mode, channels)}
    return answer(ws.index, body.question, channels, body.use_model, visitor)


@app.post("/api/slack/events")
def slack_event(body: SlackEvent, visitor: str = Visitor):
    return workspace(visitor).slack_event(body.event_id, body.channel, body.text)


@app.get("/api/plan")
def week_plan(visitor: str = Visitor):
    ws = workspace(visitor)
    with ws.lock:
        result = plan.build(ws.index)
    for item in result["items"]:
        item["posted"] = item["id"] in ws.posted
    return result


@app.post("/api/plan/polish")
def polish(body: Polish, visitor: str = Visitor):
    ws = workspace(visitor)
    with ws.lock:
        items = plan.build(ws.index)["items"]
    for item in items:
        if item["id"] == body.item_id:
            return plan.polish(item, visitor)
    raise HTTPException(404, "no such item")


@app.post("/api/plan/approve")
def approve(body: Approval, visitor: str = Visitor):
    ws = workspace(visitor)
    with ws.lock:
        ids = {i["id"] for i in plan.build(ws.index)["items"]}
    if body.item_id not in ids:
        raise HTTPException(404, "no such item")
    return ws.approve(body.item_id, body.text)


@app.get("/api/audit")
def audit(visitor: str = Visitor):
    return {"entries": workspace(visitor).audit}


@app.get("/api/eval")
def run_eval():
    return evaluate.run()


@app.post("/api/reset")
def do_reset(visitor: str = Visitor):
    reset(visitor)
    return {"ok": True}
