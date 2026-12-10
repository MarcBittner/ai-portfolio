from __future__ import annotations

import csv
import io
import time
from collections import Counter
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import evalrun, netlist, physics, proposer, sample
from .store import Store

app = FastAPI(title="Schematic intake and review service", version="0.1.0",
              description="Upload a KiCad netlist, get physics findings, review proposed fixes, release the BOM.")
store = Store()
metrics: Counter = Counter()
HERE = Path(__file__).parent


class Upload(BaseModel):
    name: str = Field("upload.net", max_length=80)
    netlist: str = Field(max_length=netlist.MAX_BYTES)


class Ask(BaseModel):
    finding_id: str = Field(max_length=120)


class Decision(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")


@app.middleware("http")
async def count_requests(request: Request, call_next):
    started = time.monotonic()
    response = await call_next(request)
    metrics[f'http_requests_total{{status="{response.status_code}"}}'] += 1
    metrics["http_request_seconds_sum"] += time.monotonic() - started
    return response


def _design(design_id: str) -> dict:
    design = store.load(design_id)
    if design is None:
        raise HTTPException(404, "no such design")
    return design


def _view(design_id: str) -> dict:
    design = _design(design_id)
    findings = physics.check(design)
    return {**design, "findings": findings, "proposals": store.proposals(design_id),
            "releasable": not any(f["severity"] == "error" for f in findings),
            "storage": {"database": store.backend, "files": store.blobs}}


def _ingest(name: str, text: str) -> dict:
    try:
        design = netlist.parse(text)
    except netlist.NetlistError as e:
        metrics['ingest_total{result="rejected"}'] += 1
        raise HTTPException(422, str(e)) from None
    design_id = store.create(name, text, design)
    metrics['ingest_total{result="accepted"}'] += 1
    view = _view(design_id)
    for f in view["findings"]:
        metrics[f'findings_total{{rule="{f["rule"]}"}}'] += 1
    return view


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "database": store.backend, "files": store.blobs}


@app.get("/", include_in_schema=False)
def page() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/sample", response_class=PlainTextResponse)
def sample_file() -> str:
    return sample.netlist()


@app.post("/api/designs", status_code=201)
def upload(body: Upload) -> dict:
    """Parse a KiCad netlist, store its parts and pins, and run every check."""
    return _ingest(body.name, body.netlist)


@app.get("/api/designs/{design_id}")
def get_design(design_id: str) -> dict:
    return _view(design_id)


@app.post("/api/designs/{design_id}/proposals", status_code=201)
def create_proposal(design_id: str, body: Ask, request: Request) -> dict:
    """Ask the model for a fix. Only a fix that passes re-checking can be approved."""
    design = _design(design_id)
    finding = next((f for f in physics.check(design) if f["id"] == body.finding_id), None)
    if finding is None:
        raise HTTPException(404, "no such open finding")
    visitor = request.headers.get("x-forwarded-for", "anon").split(",")[0]
    result = proposer.propose(design, finding, visitor)
    metrics[f'proposals_total{{source="{result["source"]}"}}'] += 1
    metrics["model_seconds_sum"] += result["model"]["seconds"]
    if result["model"]["rejected"]:
        metrics["model_answers_rejected_total"] += 1
    return store.proposal(store.add_proposal(design_id, finding["id"], result))


@app.post("/api/proposals/{proposal_id}/decision")
def decide(proposal_id: str, body: Decision) -> dict:
    p = store.proposal(proposal_id)
    if p is None:
        raise HTTPException(404, "no such proposal")
    if p["status"] != "pending":
        raise HTTPException(409, f"already {p['status']}")
    changed = None
    if body.decision == "approve":
        design = _design(p["design_id"])
        if not p["change"] or not physics.verify(design, p["finding_id"], p["change"])[0]:
            raise HTTPException(409, "this change no longer passes the checks")
        changed = physics.apply_change(design, p["change"]) | {"id": design["id"]}
    status = "approved" if changed else "rejected"
    if not store.decide(proposal_id, status, changed):
        raise HTTPException(409, "already decided")
    metrics[f'decisions_total{{decision="{status}"}}'] += 1
    return _view(p["design_id"])


@app.get("/api/designs/{design_id}/release", response_class=PlainTextResponse)
def release(design_id: str) -> str:
    """The bill of materials, only once no error is open."""
    design = _design(design_id)
    open_errors = [f for f in physics.check(design) if f["severity"] == "error"]
    if open_errors:
        raise HTTPException(409, f"blocked: {len(open_errors)} open findings")
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["ref", "value", "footprint", "fields"])
    for ref, p in sorted(design["parts"].items()):
        cells = [ref, p["value"], p["footprint"], "; ".join(f"{k}={v}" for k, v in p["fields"].items())]
        # Spreadsheet formula injection: uploaded text must not start a formula.
        writer.writerow(["'" + c if c.startswith(("=", "+", "-", "@")) else c for c in cells])
    return out.getvalue()


@app.get("/api/eval")
def evaluation() -> dict:
    return evalrun.run()


@app.get("/metrics", response_class=PlainTextResponse)
def prometheus() -> str:
    return "".join(f"schemreview_{k} {round(v, 3)}\n" for k, v in sorted(metrics.items()))
