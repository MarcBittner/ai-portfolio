from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import detection, evals, live, world
from . import investigate as inv

app = FastAPI(title="leaked-key-investigator")
PAGE = (Path(__file__).parent / "static" / "index.html").read_text()


class Run(BaseModel):
    case: str
    agent: str = "full"


class Contain(BaseModel):
    case: str
    steps: list[str] = Field(default_factory=list, max_length=30)


def known(case: str) -> str:
    if case not in world.CASES:
        raise HTTPException(404, "unknown case")
    return case


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return PAGE


@app.get("/api/cases")
def cases() -> dict:
    return {"cases": {k: {"name": c["name"], "alert": c["alert"], "events": inv.logs(k)} for k, c in world.CASES.items()},
            "agents": {k: a["name"] for k, a in inv.AGENTS.items()}}


@app.post("/api/investigate")
def investigate(body: Run) -> dict:
    if body.agent not in inv.AGENTS:
        raise HTTPException(404, "unknown agent")
    result = inv.investigate(known(body.case), body.agent)
    return {**result, "grade": evals.grade(body.case, result)}


@app.post("/api/live")
def run_live(body: Run, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or "local"
    return live.run(known(body.case), visitor)


@app.post("/api/contain")
def contain(body: Contain) -> dict:
    return inv.test_containment(known(body.case), set(body.steps))


@app.get("/api/detection")
def get_detection() -> dict:
    return {"source": detection.source(), "rows": detection.replay()}


@app.get("/api/eval")
def get_eval() -> list[dict]:
    return evals.run()
