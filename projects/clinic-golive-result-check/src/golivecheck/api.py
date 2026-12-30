import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import engine, sample
from .hl7 import BadMessage

app = FastAPI(title="Clinic go-live result check", docs_url=None, redoc_url=None, openapi_url=None)


class Setup(BaseModel):
    fixes: list[str] = Field(default_factory=list, max_length=len(engine.FIX_IDS))


class Message(Setup):
    hl7: str = Field(max_length=4000)


def _known(fixes: list[str]) -> list[str]:
    unknown = [f for f in fixes if f not in engine.FIX_IDS]
    if unknown:
        raise HTTPException(422, f"fixes: {unknown[0][:30]!r} is not a setup change")
    return fixes


@app.middleware("http")
async def no_store(request, call_next):
    length = request.headers.get("content-length", "0")
    if not length.isdigit() or int(length) > 20_000:
        return JSONResponse({"detail": "request: too large"}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/site")
def site():
    return {"site": sample.SITE, "fixes": [{"id": i, "label": label, "why": why} for i, label, why in engine.FIXES], "example": sample.EXAMPLE}


@app.post("/api/replay")
def replay(setup: Setup):
    return engine.replay(_known(setup.fixes))


@app.post("/api/message")
def message(body: Message):
    try:
        return engine.one(body.hl7, _known(body.fixes))
    except BadMessage as exc:
        raise HTTPException(422, str(exc)) from None


dist = Path(os.environ.get("WEB_DIST", "web/dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
