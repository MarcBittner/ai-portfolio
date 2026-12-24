import os
import time
from collections import deque
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import note

CALLS_PER_HOUR = 60
calls: deque[float] = deque()

app = FastAPI(title="Women's health quarter planner")


@app.middleware("http")
async def fresh_page(request, call_next):
    # The page names hashed files, so an old copy would ask for files a new version no longer has.
    r = await call_next(request)
    if r.headers.get("content-type", "").startswith("text/html"):
        r.headers["cache-control"] = "no-cache"
    return r


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/note")
async def write_note(facts: note.Facts):
    now = time.monotonic()
    while calls and calls[0] < now - 3600:
        calls.popleft()
    allowed = len(calls) < CALLS_PER_HOUR
    if allowed and os.environ.get("LLM_GATEWAY_URL"):
        calls.append(now)
    return await note.write(facts, allowed)


dist = Path(os.environ.get("WEB_DIST") or Path(__file__).resolve().parents[2] / "web" / "dist")
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
