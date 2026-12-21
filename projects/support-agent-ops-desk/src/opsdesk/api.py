"""FastAPI service and the one-page UI. State is in memory."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from opsdesk import __version__, domain, engine, llm

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="support-agent-ops-desk", version=__version__)
_rows = domain.contacts()
_card = domain.scorecard(_rows)
_audit: list[dict] = []
_runs: dict[str, dict] = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "contacts": len(_rows), "gateway": llm.configured()}


@app.get("/api/scorecard")
def scorecard() -> dict:
    return _card


@app.get("/api/changes")
def changes() -> list[dict]:
    return domain.CHANGES


@app.get("/api/disputes")
def disputes() -> list[dict]:
    return domain.DISPUTES


@app.get("/api/value")
def value() -> list[dict]:
    return domain.value()


class RunReq(BaseModel):
    kind: str
    id: str
    use_model: bool = False


@app.post("/api/run")
def run(req: RunReq, request: Request) -> dict:
    table = {"change": domain.BY_CHANGE, "dispute": domain.BY_DISPUTE}.get(req.kind)
    if table is None or req.id not in table:
        raise HTTPException(404, "unknown item")
    out = engine.run(table[req.id], req.kind, req.use_model, _visitor(request))
    out["run"] = f"r{len(_runs) + 1}"
    out["decision"] = None
    _runs[out["run"]] = out
    if len(_runs) > 200:
        _runs.pop(next(iter(_runs)))
    return out


@app.get("/api/bad-proposals/{kind}")
def bad_list(kind: str) -> list[dict]:
    src = {"change": domain.BAD_CHANGE_PROPOSALS, "dispute": domain.BAD_ROUTE_PROPOSALS}.get(kind)
    if src is None:
        raise HTTPException(404, "unknown kind")
    return [{"id": b["id"], "title": b["title"], "proposal": b["proposal"]} for b in src]


class BadReq(BaseModel):
    kind: str
    id: str


@app.post("/api/bad-proposals")
def bad_try(req: BadReq) -> dict:
    src = {"change": domain.BAD_CHANGE_PROPOSALS, "dispute": domain.BAD_ROUTE_PROPOSALS}.get(req.kind)
    bad = next((b for b in src or [] if b["id"] == req.id), None)
    if not bad:
        raise HTTPException(404, "unknown proposal")
    reason = engine.check_bad(req.kind, bad)
    return {"id": bad["id"], "title": bad["title"], "accepted": not reason, "reason": reason}


class Decision(BaseModel):
    run: str
    approve: bool


@app.post("/api/decide")
def decide(d: Decision) -> dict:
    run = _runs.get(d.run)
    if not run:
        raise HTTPException(404, "unknown run")
    shown = run["model"]["result"] if run["chosen"] == "model" else run["deterministic"]
    if run["kind"] == "dispute" and shown["route"] != "automate_with_approval":
        raise HTTPException(404, "nothing to approve: this route has no automated step waiting for a person")
    if run["kind"] == "change" and shown["verdict"] == "hold":
        raise HTTPException(404, "nothing to approve: the gate holds")
    if run["decision"]:
        raise HTTPException(409, "already decided")
    run["decision"] = "approved" if d.approve else "rejected"
    entry = {"at": time.strftime("%H:%M:%S", time.gmtime()), "kind": run["kind"], "item": run["item"],
             "decision": run["decision"], "simulated": True}
    _audit.append(entry)
    return entry


@app.get("/api/audit")
def audit() -> list[dict]:
    return _audit[-50:]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
