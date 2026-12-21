"""FastAPI service and one-page UI. State is in memory; /api/reset restores the starting corpus."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from supplieringest import __version__, data
from supplieringest.index import Index
from supplieringest.stream import Log
from supplieringest.validate import validate

STATIC = Path(__file__).parent / "static"
FEEDS = data.feeds()
GROUP = "indexer"
app = FastAPI(title="multisource-supplier-ingest-api", version=__version__)
state: dict = {}


def reset() -> None:
    state["index"] = Index()
    state["log"] = Log(4)
    state["reports"] = {}
    for rec in data.corpus():
        state["index"].put(rec)


reset()


def _known() -> set[tuple]:
    return state["index"].keys()


def _feed(fid: str) -> dict:
    if fid not in FEEDS:
        raise HTTPException(404, f"unknown feed {fid!r}")
    return FEEDS[fid]


def _public(report: dict) -> dict:
    return {k: v for k, v in report.items() if k != "clean"}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "feeds": len(FEEDS), "documents": len(state["index"].docs), "tenants": list(data.TENANTS)}


@app.get("/api/feeds")
def feeds() -> list[dict]:
    return [{"id": k, "title": v["title"], "rows": len(v["raw"]), "format": v["format"], "tenant": v["tenant"], "validated": k in state["reports"]} for k, v in FEEDS.items()]


@app.post("/api/feeds/{fid}/validate")
def validate_feed(fid: str) -> dict:
    report = validate(_feed(fid), _known())
    state["reports"][fid] = report
    return _public(report)




@app.post("/api/feeds/{fid}/publish")
def publish(fid: str) -> dict:
    report = state["reports"].get(fid)
    if report is None:
        raise HTTPException(409, "validate the feed first")
    if report["verdict"] != "accept":
        raise HTTPException(409, f"feed is quarantined: {report['bad_rate']:.1%} bad rows against a {report['threshold']:.0%} limit")
    log: Log = state["log"]
    for rec in report["clean"]:
        log.append(rec)
    return {"published": len(report["clean"]), "lag": log.lag(GROUP)}


class ConsumeIn(BaseModel):
    crash_after: int | None = None


@app.post("/api/consume")
def consume(body: ConsumeIn) -> dict:
    result = state["log"].consume(GROUP, state["index"].put, crash_after=body.crash_after)
    return {**result, "index": state["index"].stats()}


@app.get("/api/log")
def log_state() -> dict:
    log: Log = state["log"]
    return {"partitions": [{"partition": p, "records": len(log.data[p]), "committed": log.group(GROUP)[p], "lag": log.lag(GROUP)[p]} for p in range(log.partitions)], "index": state["index"].stats()}


@app.get("/api/search")
def search(q: str = "", tenant: str = "northwind-med") -> dict:
    if tenant not in data.TENANTS:
        raise HTTPException(404, f"unknown tenant {tenant!r}")
    return state["index"].search(tenant, q)


@app.post("/api/reset")
def reset_all() -> dict:
    reset()
    return {"ok": True}


@app.get("/")
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")
