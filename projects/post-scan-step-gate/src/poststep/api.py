"""FastAPI app: replay a change, preview one phone's screen, serve the page."""
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from poststep import __version__, flow, gate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="post-scan-step-gate", version=__version__, docs_url=None, redoc_url=None)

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


class ChangeIn(BaseModel):
    position: Literal["before_points", "after_points", "after_details"] = "after_points"
    waits: bool = False
    timeout_ms: int = Field(800, ge=100, le=3000)
    old_apps: Literal["skip", "send"] = "skip"
    once_per_receipt: bool = True
    percent: int = Field(5, ge=1, le=100)


class PhoneIn(ChangeIn):
    platform: Literal["ios", "android"] = "ios"
    version: str = Field("9.6", pattern=r"^\d{1,2}\.\d{1,2}$")


def _change(body: ChangeIn) -> flow.Change:
    return flow.Change(**body.model_dump(include=set(ChangeIn.model_fields)))


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.post("/api/replay")
def replay(body: ChangeIn) -> dict:
    return gate.decide(_change(body))


@app.post("/api/screen")
def phone(body: PhoneIn) -> dict:
    change = _change(body)
    major, minor = (int(x) for x in body.version.split("."))
    cards = flow.screen(change, body.platform, (major, minor), offer_ms=420)
    return {
        "cards": cards,
        "blank": "video" in cards and not flow.can_draw_video(body.platform, (major, minor)),
        "events": flow.events(change, body.platform, (major, minor)),
    }


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
