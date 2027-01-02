"""The web face: one page, one check. Nothing about a visitor is kept."""

import json
import time
from pathlib import Path
from typing import Literal

import anyio
from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from .architecture import render
from .catalog import DATA
from .changes import CHANGES, settings_difference
from .check import check
from .story import report

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Agent platform promise check", docs_url=None, redoc_url=None, openapi_url=None)
# One check at a time: they are pure computation, and a small machine runs them best in a row.
ONE_AT_A_TIME = anyio.CapacityLimiter(1)
Change = Literal["answers", "hand_over", "small_model"]
Mode = Literal["asked", "condition"]


class CheckRequest(BaseModel):
    change: Change
    mode: Mode = "asked"


async def in_a_thread(work, *args):
    # Its own event loop, so a running check does not hold up /health.
    return await anyio.to_thread.run_sync(anyio.run, work, *args, limiter=ONE_AT_A_TIME)


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/changes")
def changes():
    faults = DATA / "faults_result.json"
    return {
        "changes": [{"id": k, "title": c["title"], "words": c["words"], "condition_words": c["condition_words"],
                     "difference": {m: settings_difference(c[m]) for m in ("asked", "condition")}}
                    for k, c in CHANGES.items()],
        "faults": json.loads(faults.read_text()) if faults.exists() else None,
    }


@app.post("/api/check")
async def run_check(body: CheckRequest):
    started = time.perf_counter()
    result = await in_a_thread(report, body.change, body.mode)
    return {**result, "seconds": round(time.perf_counter() - started, 1)}


@app.get("/api/architecture.md")
async def architecture(change: Change, mode: Mode = "asked"):
    spec = CHANGES[change]
    result = await in_a_thread(check, spec[mode])
    text = render(spec["title"], mode, settings_difference(spec[mode]), result["promises"])
    return PlainTextResponse(text, media_type="text/markdown",
                             headers={"content-disposition": 'attachment; filename="architecture.md"'})
