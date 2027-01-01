"""Serves the built page and passes one question to a model. It runs nothing and keeps nothing a visitor sends."""
import mimetypes
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from . import model

DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist")).resolve()
MAX_BODY = 200_000
mimetypes.add_type("application/wasm", ".wasm")
mimetypes.add_type("text/javascript", ".js")

app = FastAPI(title="GovCloud rollback rehearsal", docs_url=None, redoc_url=None, openapi_url=None)

HEADERS = {
    # connect-src 'self' is what keeps the visitor's files from going anywhere but this server
    "Content-Security-Policy": "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; "
    "style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


@app.middleware("http")
async def guard(request: Request, call_next):
    length = request.headers.get("content-length", "")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY):
        response: Response = JSONResponse({"detail": "The request is too large."}, 422)
    else:
        response = await call_next(request)
    response.headers.update(HEADERS)
    return response


class Question(BaseModel):
    tables: str = Field(max_length=20_000)
    migrations: str = Field(min_length=1, max_length=20_000)
    running_queries: str = Field(max_length=20_000)
    candidate_queries: str = Field(max_length=20_000)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/rewrite")
def rewrite(q: Question) -> JSONResponse:
    try:
        body = {"source": "model", **model.rewrite(q.model_dump())}
    except model.NoModel as e:
        body = {"source": "none", "reason": str(e)}
    return JSONResponse(body, headers={"Cache-Control": "no-store"})


@app.get("/{path:path}")
def page(path: str, request: Request) -> Response:
    file = (DIST / (path or "index.html")).resolve()
    if not file.is_relative_to(DIST) or not file.is_file() or file.suffix == ".gz":
        return JSONResponse({"detail": "Not found"}, 404)
    hashed = file.parent.name == "assets"
    headers = {"Cache-Control": "public, max-age=31536000, immutable" if hashed else "no-cache", "Vary": "Accept-Encoding"}
    kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
    packed = file.with_name(file.name + ".gz")
    if "gzip" in request.headers.get("accept-encoding", "") and packed.is_file():
        return FileResponse(packed, media_type=kind, headers={**headers, "Content-Encoding": "gzip"})
    return FileResponse(file, media_type=kind, headers=headers)
