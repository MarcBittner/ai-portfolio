import os
from datetime import UTC, date, datetime
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import draft

app = FastAPI(title="Translated Letter Release Desk", docs_url=None, redoc_url=None, openapi_url=None)
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 100_000


def today() -> date:
    return datetime.now(UTC).date()


class Budget:
    """Model calls cost money and visitors are anonymous, so there is a cap for a day and for one moment."""

    def __init__(self, per_day: int = 300, at_once: int = 4):
        self.per_day, self.at_once = per_day, at_once
        self.day, self.used, self.running = today(), 0, 0

    def take(self) -> bool:
        if self.day != today():
            self.day, self.used = today(), 0
        if self.used >= self.per_day or self.running >= self.at_once:
            return False
        self.used += 1
        self.running += 1
        return True


calls = Budget()


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Send a content length"}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "Too much data for one letter"}, 413)
    response = await call_next(request)
    # A missing asset must not be kept either, or a new version could stay broken for a while.
    if not request.url.path.startswith("/assets/") or response.status_code >= 400:
        response.headers["cache-control"] = "no-cache" if request.method == "GET" else "no-store"
    return response


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/draft")
async def write_draft(letter: draft.Letter) -> dict:
    allowed = bool(os.environ.get("LLM_GATEWAY_URL")) and calls.take()
    try:
        return await draft.write(letter, allowed)
    finally:
        if allowed:
            calls.running -= 1


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
