"""HTTP front. Stateless: the plan and the applied fixes travel with each request."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from . import record
from .engine import Settings, trace
from .facts import PlanError, extract

HERE = Path(__file__).parent
LIMIT = 2_000_000
app = FastAPI(title="audit-trail-gap-tracer")


class TraceRequest(BaseModel):
    sample: Literal["leaky", "hardened"] = "leaky"
    plan: dict | None = None
    applied: list[str] = Field(default=[], max_length=40)
    principal: str = Field(default="platform-admin", max_length=200)
    required_days: int = Field(default=2190, ge=1, le=36500)
    window_day: int = Field(default=74, ge=0, le=3650)
    capacity: float = Field(default=8.0, ge=0.5, le=200)


@lru_cache
def sample(name: str):
    return extract(json.loads((HERE / "sample" / f"{name}.tfplan.json").read_text()))


WRONG = {
    "plan": "This is not a plan. Paste the output of: terraform show -json <planfile>.",
    "required_days": "Retention required must be a whole number from 1 to 36500 days.",
    "window_day": "Day of audit window must be a whole number from 0 to 3650.",
    "capacity": "Squad engineer-days per sprint must be a number from 0.5 to 200.",
}


def refuse(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/trace")
async def api_trace(request: Request):
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > LIMIT:
            return refuse(413, "The plan is larger than 2 MB. Trace the audit logging stack on its own.")
    try:
        req = TraceRequest.model_validate(json.loads(body or b"{}"))
        facts = extract(req.plan) if req.plan is not None else sample(req.sample)
        settings = Settings(req.principal, req.required_days, req.window_day, req.capacity, req.applied)
        result = await run_in_threadpool(trace, facts, settings)
    except PlanError as exc:
        return refuse(422, str(exc))
    except ValidationError as exc:
        first = exc.errors()[0]
        field = first["loc"][0] if first["loc"] else ""
        return refuse(422, WRONG.get(field, "The request has a wrong value."))
    except (ValueError, RecursionError):
        return refuse(422, "That is not valid JSON. Paste the output of: terraform show -json <planfile>.")
    result["record"] = record.write(result, req.required_days, req.window_day)
    return result


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
