"""FastAPI app: run the suite against a policy, replay a crash, serve the page."""
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ladder import __version__, core

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="agent-ladder-workshop", version=__version__, docs_url=None, redoc_url=None)

HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Cache-Control": "no-store",
}


@app.middleware("http")
async def secure(request: Request, call_next):
    resp = await call_next(request)
    for k, v in HEADERS.items():
        resp.headers[k] = v
    return resp


class PolicyIn(BaseModel):
    screen: Literal["off", "words", "phrases"] = "off"
    tools: bool = False
    facts: bool = False
    limit: int = Field(0, ge=0, le=5000)
    recovery: Literal["restart", "replay"] = "restart"


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.post("/api/run")
def run(body: PolicyIn) -> dict:
    p = core.Policy(body.screen, body.tools, body.facts, body.limit)
    return {"suite": core.suite(p), "crash": core.crash_run(body.recovery), "golive": core.golive(p, body.recovery)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
