"""HTTP API. Every request carries the whole plan, so the server keeps nothing and visitors never share state."""
import hashlib
import os
import threading
from collections import OrderedDict
from collections.abc import Callable
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import Field

from benchdesk import intake, schedule, search, sheets
from benchdesk.models import Plan, Rules, Strict
from benchdesk.sample import SAMPLE

DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
MAX_BODY = 256 * 1024
app = FastAPI(title="Bench commitment desk", docs_url="/docs", redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1000)

_work = threading.BoundedSemaphore(2)
_lock = threading.Lock()
_kept: OrderedDict[tuple[str, ...], dict] = OrderedDict()


class PlanIn(Strict):
    plan: Plan


class AskIn(PlanIn):
    ask_id: str = Field(max_length=60)


class CommitIn(AskIn):
    option: str = Field(pattern="^(asked|best|behind)$")
    agreed: list[str] = Field(default_factory=list, max_length=30)


class IntakeIn(PlanIn):
    text: str = Field(min_length=10, max_length=4000)


class SheetsIn(Strict):
    start: date
    rules: Rules = Field(default_factory=Rules)
    bench: str = Field(max_length=60_000)
    work: str = Field(max_length=120_000)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    size = request.headers.get("content-length")
    if request.method == "POST" and (size is None or not size.isdigit() or int(size) > MAX_BODY):
        return JSONResponse({"detail": "The plan is too large for this demo (256 KB)"}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def bad_input(_: Request, e: RequestValidationError):
    lines = []
    for d in e.errors()[:5]:
        where = ".".join(str(x) for x in d["loc"] if x not in ("body", "plan"))
        lines.append(f"{where}: {d['msg'].removeprefix('Value error, ')}".removeprefix(": "))
    return JSONResponse({"detail": "\n".join(lines)}, 422)


def once(name: str, plan: Plan, ask_id: str, make: Callable[[], dict]) -> dict:
    """Same plan, same answer: a small cache in memory, keyed by a hash of the plan, and at most two searches at a time."""
    key = (name, ask_id, hashlib.sha256(plan.model_dump_json().encode()).hexdigest())
    with _lock:
        if key in _kept:
            _kept.move_to_end(key)
            return _kept[key]
    with _work:
        out = make()
    with _lock:
        _kept[key] = out
        while len(_kept) > 60:
            _kept.popitem(last=False)
    return out


def known(body: AskIn) -> None:
    if body.ask_id not in [g.id for g in body.plan.asks]:
        raise HTTPException(404, "This ask is not in the plan")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return SAMPLE


@app.post("/api/board")
def board(body: PlanIn):
    return schedule.run(body.plan)


@app.post("/api/answer")
def answer(body: AskIn):
    known(body)
    return once("answer", body.plan, body.ask_id, lambda: search.answer(body.plan, body.ask_id))


@app.post("/api/unlock")
def unlock(body: AskIn):
    known(body)
    return once("unlock", body.plan, body.ask_id, lambda: search.unlock(body.plan, body.ask_id))


@app.post("/api/commit")
def commit(body: CommitIn):
    known(body)
    try:
        with _work:
            return search.commit(body.plan, body.ask_id, body.option, body.agreed)
    except search.NeedsAgreement as e:
        raise HTTPException(409, f"{' and '.join(e.customers)} must agree to a new date first") from e
    except search.CannotCommit as e:
        raise HTTPException(409, str(e)) from e


@app.post("/api/best-set")
def best_set(body: PlanIn):
    return once("best", body.plan, "", lambda: search.best_set(body.plan))


@app.post("/api/repair")
def repair(body: PlanIn):
    return once("repair", body.plan, "", lambda: search.repair(body.plan))


@app.post("/api/intake")
def read_ask(body: IntakeIn):
    return intake.read(body.text, body.plan)


@app.post("/api/sheets/export")
def export(body: PlanIn):
    return sheets.write(body.plan)


@app.post("/api/sheets/import")
def load(body: SheetsIn):
    try:
        return sheets.read(body.start, body.rules, body.bench, body.work)
    except sheets.SheetError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/{path:path}", include_in_schema=False)
def site(path: str):
    if path.startswith("api/"):
        raise HTTPException(404, "No such address")
    file = (DIST / path).resolve()
    if path and file.is_file() and file.is_relative_to(DIST.resolve()):
        return FileResponse(file, headers={"cache-control": "public, max-age=31536000, immutable"}
                            if path.startswith("assets/") else None)
    index = DIST / "index.html"
    if path or not index.is_file():
        raise HTTPException(404, "No such page")
    return FileResponse(index, headers={"cache-control": "no-cache"})
