import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from claimrescue import note

DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
MAX_BODY = 20_000

app = FastAPI(title="School trial claim rescue", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def guard(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if request.method == "POST" and not (length.isdigit() and 0 < int(length) <= MAX_BODY):
        return JSONResponse({"detail": "The request is empty or too large."}, 413)
    response = await call_next(request)
    response.headers["x-content-type-options"] = "nosniff"
    response.headers["referrer-policy"] = "no-referrer"
    if not request.url.path.startswith("/assets/"):
        response.headers["cache-control"] = "no-cache"
    return response


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/note")
def write_note(facts: note.Facts, request: Request) -> dict:
    return note.write(facts, request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:64])


if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True))
