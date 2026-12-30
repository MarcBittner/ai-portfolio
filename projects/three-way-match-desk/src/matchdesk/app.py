"""HTTP face of the desk. Nothing is stored: each request carries its own settings."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import data, paste, pipeline

app = FastAPI(title="Three-way match desk", docs_url=None, redoc_url=None, openapi_url=None)
STATIC = Path(__file__).parent / "static"


class Settings(BaseModel):
    dedupe: bool = False
    normalise: bool = False
    tolerance_pct: float = Field(1.0, ge=0, le=10)
    csv: str | None = Field(None, max_length=20_000)


class Send(Settings):
    already_sent: list[str] = Field(default_factory=list, max_length=1000)


@app.middleware("http")
async def guard(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > 100_000:
        return JSONResponse({"error": "The request is too large."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def result(settings: Settings) -> dict:
    extra = None if settings.csv is None else paste.parse(settings.csv)
    return pipeline.run(settings.dedupe, settings.normalise, settings.tolerance_pct, extra)


@app.exception_handler(paste.PasteError)
async def bad_paste(_: Request, e: paste.PasteError):
    return JSONResponse({"error": str(e), "field": e.field}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/source")
def source():
    return {"models": pipeline.SQL, "po_lines": data.PO_LINES}


@app.post("/api/run")
def run(settings: Settings):
    return result(settings)


@app.post("/api/send")
def send(body: Send):
    return pipeline.payload(result(body), set(body.already_sent))
