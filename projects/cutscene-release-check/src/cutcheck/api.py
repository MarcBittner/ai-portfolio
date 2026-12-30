from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import core
from .data import CAST, EPISODE, PLATFORMS, SHOTS, TAKES

app = FastAPI(title="Cutscene release check", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"
LIMIT = 100_000


class Cut(BaseModel):
    platform: str = "youtube"
    edits: dict[str, dict] = Field(default_factory=dict)


class Export(Cut):
    format: str = "edl"


class Captions(BaseModel):
    platform: str = "youtube"
    srt: str = Field(max_length=20_000)


def refuse(status, field, message):
    return JSONResponse({"field": field, "error": message}, status_code=status)


@app.middleware("http")
async def small_bodies(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > LIMIT):
        return refuse(413, "body", "request is too large")
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    return response


@app.exception_handler(core.Bad)
async def bad(_, exc):
    return refuse(422, exc.field, str(exc))


@app.exception_handler(RequestValidationError)
async def invalid(_, exc):
    first = exc.errors()[0]
    return refuse(422, ".".join(str(p) for p in first["loc"][1:]) or "body", first["msg"])


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/episode")
def episode():
    return {"episode": EPISODE, "cast": CAST, "platforms": PLATFORMS, "takes": TAKES,
            "shots": [dict(zip(("id", "title", "beat", "people", "caption"), s, strict=True)) for s in SHOTS]}


@app.post("/api/review")
def review(cut: Cut):
    return core.review(cut.platform, cut.edits)


@app.post("/api/safe-fixes")
def safe_fixes(cut: Cut):
    return {"edits": core.safe_fixes(cut.platform, cut.edits)}


@app.post("/api/compare")
def compare(cut: Cut):
    return core.compare(cut.platform)


@app.post("/api/export")
def export(cut: Export):
    result, text = core.export(cut.platform, cut.edits, cut.format)
    if text is None:
        return refuse(409, "edits", f"held back: {len(result['blockers'])} check(s) still fail")
    return PlainTextResponse(text)


@app.post("/api/captions")
def captions(body: Captions):
    return core.check_srt(body.srt, body.platform)
