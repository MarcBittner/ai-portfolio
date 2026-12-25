import asyncio
import os
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent, sample
from .board import account_state
from .checks import KINDS, check
from .ledger import Books, Line, as_csv, parse

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 4_000_000
LARGE = 200_000
one_large = asyncio.Semaphore(1)  # several large ledgers at once do not fit into the 128 MB of the container

app = FastAPI(title="Flux explanation tie-out", docs_url=None, redoc_url=None, openapi_url=None)


class LineIn(BaseModel):
    id: str = Field(max_length=60)  # room for FIX-<id>-out
    date: str = Field(pattern=r"^\d{4}-\d\d-\d\d$")
    account: str = Field(max_length=120)
    counterparty: str = Field(max_length=120)
    source: str = Field(max_length=20)
    ref: str = Field(max_length=60)
    memo: str = Field(max_length=500)
    cents: int = Field(ge=-10**14, le=10**14)


class Ask(BaseModel):
    """The page keeps the state and sends all of it, so a restart loses nothing and visitors never meet."""
    csv: str | None = None
    extra: list[LineIn] = Field([], max_length=100)
    drafts: dict[str, dict] = {}
    answers: dict[str, dict[str, str]] = {}
    signed: dict[str, str] = {}
    threshold: float = Field(5000, ge=1, le=1e9)
    allowed: float = Field(1000, ge=0, le=1e9)
    account: str | None = None
    draft: dict | None = None


@app.middleware("http")
async def headers(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"detail": "The file is larger than 4 MB. Send two months only."}, 413)
    if request.method == "POST" and "content-length" not in request.headers:
        return JSONResponse({"detail": "The request must say how long it is."}, 411)
    if int(request.headers.get("content-length") or 0) <= LARGE:
        response = await call_next(request)
    else:
        try:
            await asyncio.wait_for(one_large.acquire(), 60)
        except TimeoutError:
            return JSONResponse({"detail": "Other large ledgers are being read. Press the button again in a minute."}, 503)
        try:
            await asyncio.wait_for(request.body(), 30)
            response = await call_next(request)
        except TimeoutError:
            return JSONResponse({"detail": "The file took too long to arrive. Press the button again."}, 408)
        finally:
            one_large.release()
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    elif not request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.exception_handler(RequestValidationError)
async def bad_request(_, error):
    first = error.errors()[0]
    name = {"threshold": "Explain changes from", "allowed": "May stay open"}.get(first["loc"][-1], first["loc"][-1])
    return JSONResponse({"detail": f"{name}: {first['msg'].replace('Input', 'the value')}."}, 422)


@app.exception_handler(ValueError)
async def refused(_, error):
    return JSONResponse({"detail": str(error)}, 422)


def read(ask):
    lines = parse(ask.csv) if ask.csv is not None else sample.LINES
    known = {x.id for x in lines}
    extra = [Line(**x.model_dump()) for x in ask.extra]
    if len({x.id for x in extra} - known) != len(extra):
        raise ValueError("One of the added entries is already in the ledger.")
    return Books([*lines, *extra]), round(ask.allowed * 100), round(ask.threshold * 100)


def one(ask, books):
    if ask.account not in books.accounts:
        raise ValueError("That account is not in this ledger.")
    return ask.account


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return {"drafts": {sample.FEES: sample.FLUENT_DRAFT}, "open": sample.FEES, "late_bill": asdict(sample.LATE_BILL),
            "kinds": KINDS, "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/api/sample-file")
def sample_file():
    return Response(as_csv(sample.LINES), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="ledger.csv"'})


@app.post("/api/board")
def board(ask: Ask):
    books, allowed, threshold = read(ask)
    states = [account_state(books, a, ask.drafts.get(a), ask.answers.get(a, {}), ask.signed.get(a), allowed, threshold)
              for a in sorted(books.accounts)]
    if ask.account in books.accounts:
        shown = sorted(books.accounts[ask.account], key=lambda x: (x.counterparty, x.date, x.id))[:400]
    else:
        shown = []
    return {"prior": books.prior, "current": books.current, "accounts": states,
            "line_count": len(books.accounts[ask.account]) if ask.account in books.accounts else 0, "lines": [asdict(x) for x in shown]}


@app.post("/api/draft")
def draft(ask: Ask):
    books, allowed, threshold = read(ask)
    return agent.write(books, one(ask, books), allowed, threshold)


@app.post("/api/drill")
def drill(ask: Ask):
    books, allowed, threshold = read(ask)
    return agent.drill(books, one(ask, books), ask.draft or {}, allowed, threshold)


@app.post("/api/check")
def check_draft(ask: Ask):
    """For any other agent: send a ledger, an account and a draft, get the verdict of the same checks."""
    books, allowed, threshold = read(ask)
    return check(books, one(ask, books), ask.draft or {}, allowed, threshold)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
