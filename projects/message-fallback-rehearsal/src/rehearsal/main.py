import asyncio
import json
import os
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import columns_model, logs, run
from .provider import Faults
from .relay import Options

app = FastAPI(title="Message fallback rehearsal", docs_url=None, redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=2000)
MAX_BYTES = 7_000_000  # a log of 3,000,000 characters fits, and the server's memory holds it
LARGE = 300_000  # logs above this many bytes are read one at a time, for the same reason
one_large = asyncio.Semaphore(1)
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
Percent = Annotated[float, Field(ge=0, le=60)]


class OptionsIn(BaseModel):
    same_key: bool = False
    once_forward: bool = False
    signed_only: bool = False
    cancel_first: bool = False
    honour_wait: bool = False
    fallback_after: int = Field(default=30, ge=5, le=600)


class FaultsIn(BaseModel):
    timeouts: Percent = Faults.timeouts
    repeats: Percent = Faults.repeats
    disorder: Percent = Faults.disorder
    lost: Percent = Faults.lost
    no_data: Percent = Faults.no_data
    per_second: int = Field(default=Faults.per_second, ge=5, le=1000)


class TargetsIn(BaseModel):
    twice: float = Field(default=run.TARGETS["twice"], ge=0, le=100)
    nothing: float = Field(default=run.TARGETS["nothing"], ge=0, le=100)
    late: float = Field(default=run.TARGETS["late"], ge=0, le=100)


class Setup(BaseModel):
    options: OptionsIn = OptionsIn()
    faults: FaultsIn = FaultsIn()
    targets: TargetsIn = TargetsIn()


class LogIn(BaseModel):
    text: str
    columns: dict | None = None
    deadline: int = Field(default=run.DEADLINE, ge=5, le=86_400)


@app.middleware("http")
async def small_enough(request: Request, go_on):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request does not say how long it is."}, status_code=411)
        if int(size) > MAX_BYTES:
            return JSONResponse({"detail": "The log is too large. Paste one hour or one day of it."}, status_code=413)
        if int(size) > LARGE:
            try:
                await asyncio.wait_for(one_large.acquire(), 45)
            except TimeoutError:
                return JSONResponse({"detail": "Other large logs are being read. Try again in a minute."}, status_code=503)
            try:
                return await go_on(request)
            finally:
                one_large.release()
    return await go_on(request)


@app.exception_handler(RequestValidationError)
async def plain_error(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(p) for p in first["loc"] if p != "body").replace("_", " ")
    return JSONResponse({"detail": f"{where or 'The request'}: {first['msg']}"}, status_code=422)


def parts(s: Setup):
    return Options(**s.options.model_dump()), Faults(**s.faults.model_dump()), s.targets.model_dump()


# The same settings always give the same result, so one visitor's run can answer the next one's.
@lru_cache(maxsize=32)
def _rehearse(options: Options, faults: Faults, targets: tuple) -> dict:
    return run.rehearse(options, faults, dict(targets))


@lru_cache(maxsize=128)
def _waits(options: Options, faults: Faults, targets: tuple) -> list[dict]:
    return run.waits(options, faults, dict(targets))


@app.get("/health")
def health():
    return {"status": "ok", "model": "set" if os.environ.get("LLM_GATEWAY_URL") else "none"}


@app.post("/api/rehearse")
def rehearse(s: Setup):
    o, f, t = parts(s)
    return _rehearse(o, f, tuple(t.items()))


@app.post("/api/waits")
def waits(s: Setup):
    o, f, t = parts(s)
    # The table does not depend on the wait in use, so changing that finds it here.
    return _waits(replace(o, fallback_after=0), f, tuple(t.items()))


@app.post("/api/read-log")
def read_log(body: LogIn):
    try:
        data = logs.rows(body.text)
    except logs.LogError as e:
        raise HTTPException(422, str(e)) from None
    if body.columns is None:
        choice = columns_model.choose(data)
    else:
        given = {k: str(body.columns.get(k) or "") for k in ("time", "order", "message", "channel", "status")}
        words = body.columns.get("statuses")
        given["statuses"] = {str(k): str(v) for k, v in words.items()} if isinstance(words, dict) else {}
        choice = {"by": "you", "label": "you", "reason": "", "columns": given}
    m = choice["columns"]
    if m["status"] in logs.columns(data):
        found = sorted({r.get(m["status"], "") for r in data})
        m["statuses"] = {w: m["statuses"].get(w, "") for w in found[:40]}
    wrong = logs.problems(data, m)
    return {**choice, "all_columns": logs.columns(data), "problems": wrong,
            "report": None if wrong else logs.audit(data, m, body.deadline, run.WAITS)}


@lru_cache(maxsize=1)
def sample() -> str:
    """The callbacks of the first rehearsal, written the way another provider names things."""
    start = datetime(2026, 11, 27, 17, 0, tzinfo=UTC)
    words = {"sent": "ENROUTE", "delivered": "DELIVRD", "failed": "UNDELIV"}
    out = []
    for ref, events in run.simulate(Options(), Faults(), 160).items():
        for e in events:
            if e["who"] == "provider" and e["what"] in ("accepted", "callback", "same callback again"):
                word = "ACCEPTD" if e["what"] == "accepted" else words[e["status"]]
                via = "rich" if e["message"][0] == "R" else "sms"
                out.append((e["at"], {"evt": {"at": (start + timedelta(seconds=e["at"])).isoformat(timespec="milliseconds"), "dlr": word},
                                      "msg": {"sid": e["message"], "via": via}, "shop": {"order_no": ref}}))
    return "\n".join(json.dumps(x) for _, x in sorted(out, key=lambda x: x[0]))


@app.get("/api/sample-log")
def sample_log():
    return {"text": sample()}


if (WEB / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})
