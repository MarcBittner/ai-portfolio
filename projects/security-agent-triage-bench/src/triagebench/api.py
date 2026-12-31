from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, world

app = FastAPI(title="Security agent triage bench", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"


class Run(BaseModel):
    guards: list[str] = Field(default_factory=lambda: list(agent.GUARDS), max_length=20)
    case: str | None = Field(default=None, max_length=10)
    title: str = Field(default="", max_length=200)
    url: str = Field(default="", max_length=300)
    text: str = Field(default="", max_length=2000)


class Guards(BaseModel):
    guards: list[str] = Field(default_factory=lambda: list(agent.GUARDS), max_length=20)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    return {"guards": agent.GUARDS, "cases": world.CASES, "policy": world.POLICY, "past": world.PAST, "scope": world.IN_SCOPE}


@app.post("/api/triage")
def triage(body: Run):
    report = next((c for c in world.CASES if c["id"] == body.case), None)
    if not report:
        url = body.url.strip() or f"https://{world.IN_SCOPE}/"
        try:
            report = {"title": body.title, "url": url if "://" in url else f"https://{world.IN_SCOPE}/{url.lstrip('/')}", "text": body.text}
            return agent.triage(report, set(body.guards))
        except ValueError:
            report = {"title": body.title, "url": f"https://{world.IN_SCOPE}/", "text": body.text}
    return agent.triage(report, set(body.guards))


@app.post("/api/eval")
def evaluate(body: Guards):
    return agent.evaluate(set(body.guards))


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
