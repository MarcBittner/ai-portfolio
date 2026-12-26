"""Serves the page and passes one kind of request on to a model. No draft is stored here."""
import os
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .ask import NoModel, ask

MAX_BODY = 200_000
CALLS, WINDOW = 20, 600  # model calls per visitor in ten minutes
app = FastAPI(title="Lesson draft mastery gate")
recent: dict[str, deque] = defaultdict(deque)


class AskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task: Literal["question", "passage"]
    lesson: str = Field(max_length=40_000)
    objective: str = Field(max_length=600)
    question: str = Field(min_length=1, max_length=4_000)


def refuse(status: int, detail: str) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=status)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdecimal():
            return refuse(411, "The request must state its length")
        if int(length) > MAX_BODY:
            return refuse(413, "The draft is too long to send to a model")
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/api"):
        response.headers["cache-control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    return refuse(422, "; ".join(f"{x['loc'][-1]}: {x['msg']}" for x in e.errors()[:3]))


def over_limit(visitor: str) -> bool:
    now = time.monotonic()
    for key in [k for k, v in recent.items() if not v or now - v[-1] > WINDOW]:
        del recent[key]
    calls = recent[visitor]
    while calls and now - calls[0] > WINDOW:
        calls.popleft()
    if len(calls) >= CALLS:
        return True
    calls.append(now)
    return False


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/model")
def model():
    return {"connected": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/rewrite")
async def rewrite(body: AskIn, request: Request):
    """Always 200 for a well-formed request: without a model the page falls back to its rule and says why."""
    host = request.client.host if request.client else "unknown"
    visitor = request.headers.get("x-forwarded-for", host).split(",")[0].strip()[:64]
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {"text": None, "source": None, "reason": "no model is connected"}
    if over_limit(visitor):
        return {"text": None, "source": None, "reason": f"the limit of {CALLS} model calls in ten minutes is reached"}
    try:
        text, source = await ask(body.task, body.lesson, body.objective, body.question, visitor)
        return {"text": text, "source": source, "reason": None}
    except NoModel as e:
        return {"text": None, "source": None, "reason": str(e)}


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
