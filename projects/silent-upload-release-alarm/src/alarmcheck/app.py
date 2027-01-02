import json
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from . import alarm, checks, releases, terraform

STATIC = Path(__file__).parent / "static"
MOST_BYTES = 500


@asynccontextmanager
async def _ready(_app):
    alarm.best("errors")  # a few seconds of counting, so the first visitor does not wait for it
    yield


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=_ready)


@lru_cache(maxsize=600)
def _report(wanted: alarm.Alarm) -> dict:
    best = alarm.best("errors")
    return {
        **alarm.report(wanted),
        "terraform": terraform.render(wanted),
        "best_errors": {"above": best.above, "datapoints": best.datapoints, "score": alarm.score(best)},
    }


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": bool(releases.saved_releases())}


@app.post("/api/release")
async def release(request: Request):
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > MOST_BYTES:
            return JSONResponse({"error": "That request is too long."}, status_code=422)
    try:
        wanted = checks.parse(json.loads(body))
    except checks.BadAlarm as error:
        return JSONResponse({"error": str(error)}, status_code=422)
    except (ValueError, RecursionError):
        return JSONResponse({"error": "Send the alarm as watch, above and datapoints."}, status_code=422)
    return _report(wanted)
