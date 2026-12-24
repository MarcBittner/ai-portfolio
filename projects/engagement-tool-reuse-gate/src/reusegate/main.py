import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .fix import apply_fixes, fill, widen
from .library import WORKFLOWS
from .market import ENOUGH, MARKET, Clue, clues, fits, without
from .scan import scan
from .second_look import look
from .sheet import Client, SheetError, parse
from .verdict import judge

STATIC = Path(__file__).parent / "static"
CALLS_PER_HOUR = 120
MAX_BODY = 400_000  # bytes; the longest texts the page may send stay well below
WHAT = {"sector": "Sector", "region": "Region", "owner": "Ownership", "size": "Number of sites"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient() as http:
        app.state.http, app.state.calls = http, []
        yield


app = FastAPI(title="Engagement tool reuse gate", lifespan=lifespan)


class Work(BaseModel):
    text: str = Field(max_length=20_000)
    sheet: str = Field(max_length=10_000)
    hints: list[tuple[str, str]] = Field(default=[], max_length=20)


class Judged(Work):
    keep: dict[str, str] = Field(default={}, max_length=200)
    approval: str = Field(default="", max_length=200)
    read: bool = False


class Fix(Work):
    keys: list[str] | None = Field(default=None, max_length=300)


class Fill(Work):
    values: dict[str, Annotated[str, Field(max_length=300)]] = Field(max_length=100)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if "transfer-encoding" in request.headers or not length.isdigit() or int(length) > MAX_BODY:
        says = "This is too much text. A workflow may have 20,000 characters, a sheet 10,000."
        return JSONResponse({"error": says}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
def bad_request(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = {"text": "the workflow", "sheet": "the engagement sheet"}.get(first["loc"][-1], str(first["loc"][-1]))
    limit = first.get("ctx", {}).get("max_length")
    what = "is missing or has the wrong form"
    if limit and "too_long" in first["type"]:
        what = f"is too long. The limit is {limit:,}"
    return JSONResponse({"error": f"{where[:1].upper()}{where[1:]} {what}."}, 422)


@app.exception_handler(SheetError)
def bad_sheet(_: Request, e: SheetError):
    return JSONResponse({"error": str(e), "where": "sheet"}, 422)


def result(text: str, client: Client, hints, keep, approval: str, read: bool) -> dict:
    s = scan(text, client, MARKET, hints)
    v = judge(s, client, keep, approval, text, read)
    first: dict[str, Clue] = {}
    for c in clues(text):
        first.setdefault(c.what, c)
    rows = [{"what": WHAT[k], "says": first[k].text, "without": len(fits(without(s.described, {k}), MARKET))}
            for k in WHAT if k in s.described and k in first]
    return {
        "verdict": v.__dict__,
        "findings": [{"key": f.key, "keep_key": f.keep_key, "kind": f.kind, "text": f.text, "start": f.start,
                      "end": f.end, "why": f.why, "sure": f.sure, "becomes": f.becomes} for f in s.findings],
        "fits": s.fits, "names": s.names, "clues": rows, "enough": ENOUGH,
        "change": [WHAT[k].lower() for k in WHAT if k in s.change], "after": s.after, "terms": client.terms,
    }


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    out = [w | {"saves": w["rebuilt"] * w["hours"], "terms": parse(w["sheet"]).terms} for w in WORKFLOWS]
    return {"workflows": sorted(out, key=lambda w: -w["saves"]), "market": [c.__dict__ for c in MARKET]}


@app.post("/api/scan")
def scan_text(body: Judged):
    return result(body.text, parse(body.sheet), body.hints, body.keep, body.approval, body.read)


@app.post("/api/fix")
def fix(body: Fix):
    return {"text": apply_fixes(body.text, parse(body.sheet), MARKET, body.keys)}


@app.post("/api/widen")
def widen_text(body: Work):
    return {"text": widen(body.text, parse(body.sheet), MARKET)}


@app.post("/api/fill")
def fill_text(body: Fill):
    return fill(body.text, body.values, parse(body.sheet), MARKET)


@app.post("/api/look")
async def second_look(body: Work, request: Request):
    client = parse(body.sheet)
    calls, now = request.app.state.calls, time.monotonic()
    calls[:] = [t for t in calls if now - t < 3600]
    may_ask = len(calls) < CALLS_PER_HOUR
    if may_ask:
        calls.append(now)
    return await look(body.text, client, MARKET, request.app.state.http, may_ask)


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=STATIC), name="static")
