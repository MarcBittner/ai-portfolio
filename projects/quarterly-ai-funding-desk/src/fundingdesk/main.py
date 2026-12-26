import os
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict
from starlette.exceptions import HTTPException

from . import brief
from .engine import plan
from .model import Inputs, SheetError
from .sample import sample
from .sheet import read_sheet, write_sheet

MAX_BODY = 200_000
BRIEFS_PER_HOUR = 60
app = FastAPI(title="Quarterly AI funding desk")
searching = threading.Semaphore(2)  # a search holds some tens of megabytes
briefs: list[float] = []
briefs_lock = threading.Lock()


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Sheet(Strict):
    text: str


class TooBig:
    """Stops reading a body at the limit, whatever its header says."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.inner(scope, receive, send)
        parts, size, more = [], 0, True
        while more:
            m = await receive()
            if m["type"] != "http.request":
                return None
            parts.append(m.get("body", b""))
            size += len(parts[-1])
            more = m.get("more_body", False)
            if size > MAX_BODY:
                answer = JSONResponse({"problems": ["This is too large. One agenda is 16 asks at most."]}, 413)
                return await answer(scope, receive, send)
        body = b"".join(parts)
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return await self.inner(scope, replay, send)


app.add_middleware(TooBig)


@app.exception_handler(SheetError)
def sheet_error(_: Request, e: SheetError):
    return JSONResponse({"problems": e.problems}, 422)


@app.exception_handler(RequestValidationError)
def bad_input(_: Request, e: RequestValidationError):
    problems = []
    for x in e.errors():
        inner = x.get("ctx", {}).get("error")
        if isinstance(inner, SheetError):
            problems += inner.problems
            continue
        where, asks = [str(p) for p in x["loc"][1:]], []
        if len(where) > 2 and where[0] == "asks" and isinstance(e.body, dict):
            try:
                asks = [str(e.body["asks"][int(where[1])]["name"])[:60]]
            except (KeyError, IndexError, TypeError, ValueError):
                asks = []
            where = where[2:] if asks else where
        problems.append(f"{': '.join([*asks, '.'.join(where)])}: {x['msg'].removeprefix('Value error, ')}")
    return JSONResponse({"problems": problems[:12]}, 422)


@app.exception_handler(404)
def not_found(request: Request, _: HTTPException):
    """There is one page, so a mistyped address leads to it."""
    if request.method == "GET" and not request.url.path.startswith(("/api/", "/assets/")):
        return RedirectResponse("/")
    return JSONResponse({"problems": ["There is nothing at this address."]}, 404)


def solve(inputs: Inputs) -> dict:
    with searching:
        return plan(inputs, datetime.now(UTC).date())


def may_ask_model() -> bool:
    """One shared limit, so that a public page cannot run up a bill."""
    with briefs_lock:
        now = time.monotonic()
        briefs[:] = [t for t in briefs if now - t < 3600]
        if len(briefs) >= BRIEFS_PER_HOUR:
            return False
        briefs.append(now)
        return True


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def get_sample():
    return sample().model_dump(mode="json")


@app.post("/api/plan")
def post_plan(inputs: Inputs):
    return solve(inputs)


@app.post("/api/sheet")
def post_sheet(sheet: Sheet):
    asks, processes = read_sheet(sheet.text)
    return {"asks": [a.model_dump(mode="json") for a in asks], "processes": [p.model_dump() for p in processes]}


@app.post("/api/sheet/text")
def post_sheet_text(inputs: Inputs):
    return {"text": write_sheet(inputs.asks, inputs.processes)}


@app.post("/api/brief")
def post_brief(inputs: Inputs):
    p = solve(inputs)
    if p["status"] != "ok":
        raise SheetError(["There is no plan to write about yet. Make the required work fit first."])
    if os.environ.get("LLM_GATEWAY_URL") and not may_ask_model():
        def busy(*_):
            raise ValueError
        note = "The model's hourly limit is used up. Every sentence was written by rules."
        return brief.write(p, busy) | {"note": note}
    return brief.write(p)


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
