"""HTTP layer. The browser holds the rules and any file a visitor sent; each request rebuilds the answer from them."""

import csv
import io
import json
import logging
import sys
import threading
from collections import OrderedDict
from importlib import resources
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from .gate import verdict
from .landing import NAMES, Landed, land, make_manifest
from .models import LandRequest, Manifest, ManifestRequest, RunRequest, State, TraceRequest
from .pipeline import Result, RuleError, compute, input_id
from .rules import sentences
from .trace import trace

DATA = resources.files("tieout").joinpath("data")
MASTERS: dict = json.loads(DATA.joinpath("masters.json").read_text())
MANIFESTS = {k: Manifest(**v) for k, v in json.loads(DATA.joinpath("manifests.json").read_text()).items()}
SAMPLES = {k: DATA.joinpath(m.file).read_text() for k, m in MANIFESTS.items()}
MAX_BODY = 1_500_000

logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
app = FastAPI(title="Multi-ERP planning tie-out", docs_url=None, redoc_url=None)

_kept: OrderedDict[str, Result] = OrderedDict()
_lock = threading.RLock()


class Refused(Exception):
    def __init__(self, status: int, message: str, **more: Any):
        self.status, self.body = status, {"error": message, **more}


@app.exception_handler(Refused)
async def refused(_: Request, e: Refused) -> JSONResponse:
    return JSONResponse(e.body, e.status)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    where = " ".join(str(x) for x in first["loc"] if x != "body")
    return JSONResponse({"error": f"That can't be used: {where}: {first['msg']}."}, 422)


@app.exception_handler(HTTPException)
async def not_here(request: Request, e: HTTPException) -> Response:
    if request.url.path.startswith("/api/"):
        return JSONResponse({"error": "There is nothing at this address."}, e.status_code)
    return HTMLResponse(
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        "<title>No such page</title><body style='font:16px/1.5 system-ui;padding:24px'>"
        '<h1>No such page</h1><p><a href="/">Open the tie-out</a></p></body></html>',
        e.status_code,
    )


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"error": "The request has no length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"error": "That is too large. A file may have 300,000 characters."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store" if request.url.path.startswith("/api/") else "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def landed_files(state: State) -> dict[str, Landed]:
    out = {}
    for source, text in SAMPLES.items():
        sent = state.files.get(source)  # type: ignore[call-overload]
        got = (
            land(source, sent.text, sent.manifest, MASTERS) if sent else land(source, text, MANIFESTS[source], MASTERS)
        )
        if not got.ok:
            raise Refused(
                422, f"{NAMES[source]}: this file did not pass its checks, so it is not used.", checks=got.checks
            )
        out[source] = got
    return out


def result_for(state: State) -> Result:
    """One run at a time, and the last few are kept in memory: both keep the small machine within its limit.

    A result made from a visitor's own file is never kept."""
    with _lock:
        files = landed_files(state)
        key = input_id(files, state)
        if key in _kept:
            _kept.move_to_end(key)
            return _kept[key]
        try:
            r = compute(files, MASTERS, state)
        except RuleError as e:
            raise Refused(422, str(e)) from None
        if state.files:
            return r
        _kept[key] = r
        while len(_kept) > 4:
            _, old = _kept.popitem(last=False)
            if old.con:
                old.con.close()
        return r


def answer(req: RunRequest) -> dict:
    r = result_for(req.state)
    return {
        "run_id": r.run_id,
        "calendar": req.state.calendar,
        "tolerance": req.tolerance,
        "verdict": verdict(r, req.tolerance),
        "tieout": r.tieout,
        "exceptions": r.exceptions,
        "gold": r.gold,
        "periods": r.periods,
        "steps": r.steps,
        "rules": sentences(req.state, MASTERS),
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/reference")
def reference() -> dict:
    return {
        "names": NAMES,
        "products": MASTERS["products"],
        "customers": MASTERS["customers"],
        "files": {k: {"text": SAMPLES[k], "manifest": MANIFESTS[k].model_dump()} for k in SAMPLES},
        "fx": MASTERS["fx"],
        "crosswalk": [x for x in MASTERS["item_crosswalk"]],
    }


@app.post("/api/run")
def run(req: RunRequest) -> dict:
    return answer(req)


@app.post("/api/trace")
def trace_cell(req: TraceRequest) -> dict:
    with _lock:
        return trace(result_for(req.state), req)


@app.post("/api/land")
def land_file(req: LandRequest) -> dict:
    got = land(req.source, req.text, req.manifest, MASTERS)
    return {"ok": got.ok, "checks": got.checks, "sha256": got.sha256}


@app.post("/api/manifest")
def manifest(req: ManifestRequest) -> dict:
    try:
        return make_manifest(req.source, req.text, MASTERS).model_dump()
    except ValidationError:
        raise Refused(422, "The totals of this text are too large for a manifest.") from None


@app.post("/api/publish")
def publish(req: RunRequest) -> dict:
    a = answer(req)
    if not a["verdict"]["ready"]:
        raise Refused(409, "Not published.", blocks=a["verdict"]["blocks"])
    whole = {p["key"] for p in a["periods"] if p["complete"]}
    lines = [g for g in a["gold"] if g["period"] in whole]
    return {
        "run_id": a["run_id"],
        "periods": a["verdict"]["publishes"],
        "gaps": a["verdict"]["gaps"],
        "units": sum(g["units"] for g in lines),
        "usd_cents": sum(g["usd_cents"] for g in lines),
    }


@app.post("/api/planning-table")
async def planning_table(request: Request, req: RunRequest) -> Response:
    a = await run_in_threadpool(answer, req)
    if not a["verdict"]["ready"]:
        raise Refused(409, "Not published, so there is nothing to download.", blocks=a["verdict"]["blocks"])
    whole = {p["key"] for p in a["periods"] if p["complete"]}
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["run_id", "period", "sku", "customer", "source", "method", "units_each", "net_usd"])
    for g in a["gold"]:
        if g["period"] in whole:
            w.writerow(
                [
                    a["run_id"],
                    g["period"],
                    g["sku"],
                    g["customer"],
                    g["source"],
                    "split" if g["is_split"] else "recorded",
                    g["units"],
                    f"{g['usd_cents'] / 100:.2f}",
                ]
            )
    return Response(
        out.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="planning-table-{a["run_id"]}.csv"'},
    )


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True))
