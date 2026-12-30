from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import checks, content, engine

app = FastAPI(title="Care journey launch desk")
STATIC = Path(__file__).parent / "static"


class Message(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    text: str = Field(min_length=1, max_length=400)


class Settings(BaseModel):
    rules: dict[str, bool] = Field(default_factory=dict, max_length=10)
    writer: Literal["approved", "careless"] = "approved"


class Chat(Settings):
    messages: list[Message] = Field(max_length=40)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/journey")
def journey():
    return {"greeting": content.GREETING, "rules": engine.RULES}


@app.post("/api/chat")
def chat(body: Chat):
    return engine.replay([m.model_dump() for m in body.messages], body.rules, body.writer)


@app.post("/api/check")
def check(body: Settings):
    return checks.run(body.rules, body.writer)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
