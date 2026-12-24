"""Serves the page and the plan. Nothing is kept between two requests: the browser holds the network."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from .network import InputError, NetworkIn, Strict, load
from .report import report
from .work import Settings

HERE = Path(__file__).parent
SAMPLE = json.loads((HERE / "sample.json").read_text())
MAX_BODY = 600_000

app = FastAPI(title="Dark site certificate planner", docs_url=None, redoc_url=None)


class Edit(Strict):
    day: date | None = None
    skip: bool = False


class Ask(Strict):
    network: NetworkIn
    settings: Settings = Settings()
    edits: Annotated[dict[str, Edit], Field(max_length=500)] = {}


@app.middleware("http")
async def limits(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY or "transfer-encoding" in request.headers):
        response = JSONResponse({"error": f"The input is too long. The limit is {MAX_BODY // 1000} KB in all."}, 413)
    else:
        response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, no-store" if request.url.path.startswith("/api") else "no-cache"
    return response


@app.exception_handler(InputError)
async def wrong_input(_: Request, e: InputError):
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def wrong_request(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    if first["type"] == "json_invalid":
        return JSONResponse({"error": "The request is not JSON that can be read."}, 422)
    names = {
        "settings": "Rules",
        "crl_days": "Life of a CRL",
        "certificate_days": "Life of a certificate",
        "spare_days": "Days to spare",
        "ca_setup_days": "Days to set up a CA",
        "days": "Days to look ahead",
        "today": "Today",
    }
    place = [str(p) for p in first["loc"] if p != "body"]
    where = names.get(place[-1] if place else "", " ".join(place) or "The request")
    kind, limit = first["type"], first.get("ctx", {})
    if kind.startswith("date"):
        said = "this is not a date"
    elif kind in ("greater_than_equal", "less_than_equal"):
        said = f"it must be at {'least' if 'ge' in limit else 'most'} {limit.get('ge', limit.get('le'))}"
    elif kind.startswith("int"):
        said = "it must be a whole number"
    elif kind in ("model_type", "model_attributes_type", "dict_type", "list_type"):
        said = "this part does not look like a saved network file"
    else:
        said = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"error": f"{where}: {said}."}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return {"network": SAMPLE, "settings": Settings().model_dump(), "edits": {}}


@app.post("/api/plan")
def post_plan(ask: Ask):
    return report(load(ask.network), ask.settings, {k: e.model_dump() for k, e in ask.edits.items()})


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/", StaticFiles(directory=HERE / "static"), name="static")
