import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .agent import run_agent
from .catalog import CONTROL_IDS, CONTROLS, PROPOSED
from .review import requirements_markdown, review

WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))

app = FastAPI(title="AI agent security architecture review")


class Design(BaseModel):
    controls: list[str] = Field(default_factory=list, max_length=len(CONTROL_IDS))


class Attempt(Design):
    message: str = Field(min_length=1, max_length=600)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/catalog")
def catalog():
    return {"controls": CONTROLS, "proposed": PROPOSED}


@app.post("/api/review")
def post_review(design: Design):
    return review(design.controls)


@app.post("/api/requirements", response_class=PlainTextResponse)
def post_requirements(design: Design):
    return requirements_markdown(review(design.controls))


@app.post("/api/attempt")
def attempt(a: Attempt):
    run = run_agent(a.message, a.controls)
    return {"trace": run.trace, "reply": run.reply, "sent": run.sent}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")
