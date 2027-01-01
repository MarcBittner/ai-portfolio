"""Serves the built page and words the message to the contributor. There is no route that takes a picture."""
import mimetypes
import os
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from . import message

WEB = Path(os.environ.get("WEB_DIST") or Path(__file__).resolve().parents[2] / "web" / "dist")
FILES = {"/" + p.relative_to(WEB).as_posix(): p for p in WEB.rglob("*") if p.is_file()} if WEB.is_dir() else {}
MAX_BODY = 20_000
MODEL_CALLS_AN_HOUR = 120
TYPES = {".wasm": "application/wasm", ".js": "text/javascript", ".task": "application/octet-stream"}
HEADERS = {
    # connect-src 'self': the page can talk to this server only, and this server takes no picture.
    "content-security-policy": "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; "
                               "img-src 'self' blob: data:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'",
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",
}

app = FastAPI(title="Selfie set repair desk", docs_url=None, redoc_url=None, openapi_url=None)
_calls: list[float] = []


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            return JSONResponse({"detail": "The request is too large."}, 413, HEADERS)
    answer = await call_next(request)
    for k, v in HEADERS.items():
        answer.headers[k] = v
    return answer


@app.get("/health")
def health():
    return {"ok": True, "page": "/index.html" in FILES}


@app.post("/api/message")
async def api_message(facts: message.Facts):
    now = time.monotonic()
    _calls[:] = [t for t in _calls if now - t < 3600]
    model = bool(os.environ.get("LLM_GATEWAY_URL"))
    if model and len(_calls) >= MODEL_CALLS_AN_HOUR:
        body = {"text": message.fixed_text(facts), "source": "rules", "note": "Fixed text. The model has done its share for this hour."}
    else:
        if model:
            _calls.append(now)
        body = await message.write(facts)
    return JSONResponse(body, headers={"cache-control": "private, no-store"})


@app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
def page(path: str, request: Request):
    key = "/" + (path or "index.html")
    found = FILES.get(key)
    if not found or key.endswith(".gz"):
        return HTMLResponse('<!doctype html><meta name="viewport" content="width=device-width"><title>Not here</title>'
                            '<p>There is no page here. <a href="/">Open the selfie set repair desk</a></p>', 404)
    kind = TYPES.get(found.suffix) or mimetypes.guess_type(found.name)[0] or "application/octet-stream"
    headers = {"cache-control": "public, max-age=31536000, immutable" if key.startswith("/assets/") else "no-cache"}
    packed = FILES.get(key + ".gz")
    if packed:
        headers["vary"] = "accept-encoding"
        if "gzip" in request.headers.get("accept-encoding", ""):
            return FileResponse(packed, media_type=kind, headers={**headers, "content-encoding": "gzip"})
    return FileResponse(found, media_type=kind, headers=headers)
