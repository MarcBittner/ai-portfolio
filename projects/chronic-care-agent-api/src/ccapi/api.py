from __future__ import annotations

import time
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse

from . import agent, rules, state
from .fhir_source import PATIENTS as SOURCE_PATIENTS
from .fhir_source import TransientError
from .models import Decision, Review
from .sync import sync_patient

app = FastAPI(title="chronic-care-agent-api", version="0.1.0",
              description="Backend for a physician-supervised chronic-care agent. Interactive docs at /docs.")
STATIC = Path(__file__).parent / "static"


@app.middleware("http")
async def observe(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    request.state.rid = rid
    t0 = time.perf_counter()
    resp = await call_next(request)
    ms = (time.perf_counter() - t0) * 1000
    route = request.scope.get("route")
    path = getattr(route, "path", request.url.path)
    state.COUNTERS[f'http_requests_total{{path="{path}",status="{resp.status_code}"}}'] += 1
    state.COUNTERS["http_request_ms_sum"] += int(ms)
    resp.headers["x-request-id"] = rid
    if request.url.path.startswith("/api/"):
        state.event("http", rid, method=request.method, path=request.url.path, status=resp.status_code, ms=round(ms, 1))
    return resp


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[-1].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/patients")
def patients() -> list[dict[str, Any]]:
    out = []
    for pid, p in SOURCE_PATIENTS.items():
        known = state.PATIENTS.get(pid)
        out.append({"id": pid, "name": p["name"], "condition": p["condition"], "synced": known is not None})
    return out


@app.post("/api/patients/{patient_id}/sync")
def sync(patient_id: str, request: Request) -> dict[str, Any]:
    if patient_id not in SOURCE_PATIENTS:
        raise HTTPException(404, "unknown patient")
    rid = request.state.rid
    try:
        res = sync_patient(state.SOURCE, patient_id)
    except TransientError as e:
        state.event("sync_failed", rid, patient=patient_id, error=str(e))
        raise HTTPException(502, "third-party FHIR service unavailable after retries") from e
    state.PATIENTS[patient_id] = res["patient"]
    state.READINGS[patient_id] = res["readings"]
    state.QUARANTINE[patient_id] = res["quarantined"]
    state.event("sync", rid, patient=patient_id, attempts=res["attempts"], accepted=len(res["readings"]),
                quarantined=len(res["quarantined"]))
    flags = rules.evaluate(res["readings"])
    return {"patient": res["patient"].model_dump(), "attempts": res["attempts"], "retry_log": res["retry_log"],
            "readings": [r.model_dump(mode="json") for r in res["readings"]],
            "quarantined": [q.model_dump() for q in res["quarantined"]],
            "flags": [f.model_dump() for f in flags]}


@app.post("/api/patients/{patient_id}/draft")
def draft(patient_id: str, request: Request) -> Review:
    p = state.PATIENTS.get(patient_id)
    if p is None:
        raise HTTPException(409, "sync the patient first")
    flags = rules.evaluate(state.READINGS[patient_id])
    d = agent.draft(p, flags, visitor(request))
    urgent = any(f.severity == "urgent" for f in flags)
    rev = Review(id=len(state.REVIEWS) + 1, patient_id=patient_id, flags=flags, draft=d, urgent=urgent)
    state.REVIEWS.append(rev)
    state.event("draft", request.state.rid, review=rev.id, patient=patient_id, source=d.source, urgent=urgent,
                problems=d.problems)
    return rev


@app.get("/api/reviews")
def reviews() -> list[Review]:
    return state.REVIEWS


@app.post("/api/reviews/{review_id}/decision")
def decide(review_id: int, body: Decision, request: Request) -> Review:
    rev = next((r for r in state.REVIEWS if r.id == review_id), None)
    if rev is None:
        raise HTTPException(404, "unknown review")
    if rev.status != "pending":
        raise HTTPException(409, f"already {rev.status}")
    if body.action == "edit":
        if not body.text:
            raise HTTPException(422, "edit needs replacement text")
        if problems := agent.check(body.text, rev.flags):
            raise HTTPException(422, "edited text failed the safety check: " + "; ".join(problems))
        rev.status, rev.final_text = "edited", body.text
    elif body.action == "approve":
        rev.status, rev.final_text = "approved", rev.draft.text
    else:
        rev.status = "rejected"
    rev.reviewer = body.reviewer
    state.event("decision", request.state.rid, review=rev.id, action=body.action, reviewer=body.reviewer, urgent=rev.urgent)
    return rev


@app.get("/api/events")
def events() -> list[dict[str, Any]]:
    return list(state.AUDIT)[-60:][::-1]


@app.post("/api/reset")
def reset() -> dict[str, bool]:
    state.reset()
    return {"ok": True}


@app.get("/metrics", response_class=PlainTextResponse)
def metrics() -> str:
    return "".join(f"{k} {v}\n" for k, v in sorted(state.COUNTERS.items()))
