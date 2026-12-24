"""Serves the built page and passes one kind of question to a model. It keeps nothing."""
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from .model import MAX_CODE, Limits, repair

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "out")).resolve()
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".json": "application/json", ".wasm": "application/wasm", ".svg": "image/svg+xml", ".txt": "text/plain; charset=utf-8"}

app = FastAPI(title="Agent change counterexample desk", docs_url=None, redoc_url=None, openapi_url=None)
limits = Limits(per_visitor_hour=10, per_day=int(os.environ.get("LLM_DAY_CAP", "200")))


class RepairRequest(BaseModel):
    code: str = Field(min_length=1, max_length=MAX_CODE)
    comment: str = Field(min_length=1, max_length=6000)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "page": (WEB / "index.html").is_file()}


@app.post("/api/repair")
async def post_repair(body: RepairRequest, request: Request) -> dict:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    visitor = forwarded or (request.client.host if request.client else "unknown")
    return await repair(body.code, body.comment, visitor, limits)


@app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
def page(path: str, request: Request) -> Response:
    file = (WEB / (path or "index.html")).resolve()
    if not file.is_relative_to(WEB) or not file.is_file() or file.suffix in (".br", ".gz"):
        lost = WEB / "404.html"
        if "text/html" in request.headers.get("accept", "") and lost.is_file():
            return FileResponse(lost, 404, {"cache-control": "no-cache"}, TYPES[".html"])
        raise HTTPException(404, "There is no such page.")
    hashed = path.startswith("_next/static/") or (path.startswith("engine/") and path != "engine/worker.js")
    headers = {"cache-control": "public, max-age=31536000, immutable" if hashed else "no-cache", "vary": "accept-encoding",
               "x-content-type-options": "nosniff"}
    accepted = {e.split(";")[0].strip() for e in request.headers.get("accept-encoding", "").split(",")}
    for name, suffix in (("br", ".br"), ("gzip", ".gz")):
        packed = file.with_name(file.name + suffix)
        if name in accepted and packed.is_file():
            headers["content-encoding"] = name
            return FileResponse(packed, media_type=TYPES.get(file.suffix, "application/octet-stream"), headers=headers)
    return FileResponse(file, media_type=TYPES.get(file.suffix, "application/octet-stream"), headers=headers)
