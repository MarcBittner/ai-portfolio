"""FastAPI service and one-page UI. Each visitor has their own state in memory, keyed by a cookie; /api/reset drops it."""

from __future__ import annotations

import re
import uuid
from collections import OrderedDict
from pathlib import Path
from threading import RLock

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel

from feedcheck import __version__, data
from feedcheck.index import Index
from feedcheck.stream import Log
from feedcheck.validate import validate

STATIC = Path(__file__).parent / "static"
FEEDS = data.feeds()
GROUP = "indexer"
app = FastAPI(title="domain-feed-ingest-validator", version=__version__)
COOKIE = "visit"
MAX_VISITORS = 100
states: OrderedDict[str, dict] = OrderedDict()
lock = RLock()


def _new_state() -> dict:
    index = Index()
    for rec in data.corpus():
        index.put(rec)
    return {"index": index, "log": Log(4), "reports": {}, "published": set()}


PRISTINE = _new_state()


def reset() -> None:
    states.clear()


def visitor(request: Request, response: Response) -> str:
    vid = request.cookies.get(COOKIE, "")
    if not re.fullmatch(r"[0-9a-f]{32}", vid):
        vid = uuid.uuid4().hex
        response.set_cookie(COOKIE, vid, httponly=True, samesite="lax")
    return vid


def _read(vid: str) -> dict:
    """PRISTINE is shared, so only _write may be used by anything that changes state."""
    with lock:
        return states.get(vid, PRISTINE)


def _write(vid: str) -> dict:
    with lock:
        if vid not in states:
            states[vid] = _new_state()
            while len(states) > MAX_VISITORS:
                states.popitem(last=False)
        states.move_to_end(vid)
        return states[vid]


def _feed(fid: str) -> dict:
    if fid not in FEEDS:
        raise HTTPException(404, f"unknown feed {fid!r}")
    return FEEDS[fid]


def _public(report: dict) -> dict:
    return {k: v for k, v in report.items() if k != "clean"}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "feeds": len(FEEDS), "documents": len(PRISTINE["index"].docs)}


@app.get("/api/feeds")
def feeds(vid: str = Depends(visitor)) -> list[dict]:
    reports = _read(vid)["reports"]
    return [{"id": k, "title": v["title"], "rows": len(v["records"]), "validated": k in reports} for k, v in FEEDS.items()]


@app.post("/api/feeds/{fid}/validate")
def validate_feed(fid: str, vid: str = Depends(visitor)) -> dict:
    records = _feed(fid)["records"]
    with lock:
        state = _write(vid)
        report = validate(records, set(state["index"].by_domain))
        state["reports"][fid] = report
    return _public(report)


@app.post("/api/feeds/{fid}/publish")
def publish(fid: str, vid: str = Depends(visitor)) -> dict:
    with lock:
        report = _read(vid)["reports"].get(fid)
        if report is None:
            raise HTTPException(409, "validate the feed first")
        if report["verdict"] != "accept":
            raise HTTPException(409, f"feed is quarantined: {report['bad_rate']:.1%} bad rows against a {report['threshold']:.0%} limit")
        state = _write(vid)
        log: Log = state["log"]
        already = fid in state["published"]
        if not already:
            state["published"].add(fid)
            for rec in report["clean"]:
                log.append(rec)
        return {"published": 0 if already else len(report["clean"]), "already": already, "lag": log.lag(GROUP)}


class ConsumeIn(BaseModel):
    crash_after: int | None = None


@app.post("/api/consume")
def consume(body: ConsumeIn, vid: str = Depends(visitor)) -> dict:
    with lock:
        state = _write(vid)
        log: Log = state["log"]
        before = sum(log.group(GROUP))
        result = log.consume(GROUP, state["index"].put, crash_after=body.crash_after)
        uncommitted = result["handled"] - (sum(result["committed"]) - before)
        return {**result, "uncommitted": uncommitted, "index": state["index"].stats()}


@app.get("/api/log")
def log_state(vid: str = Depends(visitor)) -> dict:
    with lock:
        state = _read(vid)
        log: Log = state["log"]
        off = log.committed.get(GROUP, [0] * log.partitions)
        return {"partitions": [{"partition": p, "records": len(log.data[p]), "committed": off[p], "lag": len(log.data[p]) - off[p]} for p in range(log.partitions)], "index": state["index"].stats()}


@app.get("/api/search")
def search(q: str = "", vid: str = Depends(visitor)) -> dict:
    with lock:
        return _read(vid)["index"].search(q)


@app.post("/api/reset")
def reset_all(vid: str = Depends(visitor)) -> dict:
    with lock:
        states.pop(vid, None)
    return {"ok": True}


@app.get("/")
def home(request: Request) -> FileResponse:
    page = FileResponse(STATIC / "index.html")
    visitor(request, page)
    return page
