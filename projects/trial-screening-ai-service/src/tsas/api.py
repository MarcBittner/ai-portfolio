import hashlib
import json
import time
import uuid
from collections import Counter
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from tsas import domain, evaluate, gateway
from tsas.extract import extract
from tsas.screen import screen

app = FastAPI(title="trial-screening-ai-service")
STATIC = Path(__file__).parent / "static"
AUDIT: list[dict] = []
STATS = {"requests": Counter(), "extractions": Counter(), "latency_ms": []}


class Note(BaseModel):
    text: str = Field(min_length=10, max_length=4000)
    use_ai: bool = True


class Confirm(BaseModel):
    text: str = Field(min_length=10, max_length=4000)
    reviewer: str = Field(default="", max_length=60)
    action: str = Field(pattern="^(enroll|hold)$")


@app.middleware("http")
async def trace(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    resp = await call_next(request)
    STATS["requests"][f"{request.method} {request.url.path.split('/')[1] or '/'} {resp.status_code}"] += 1
    resp.headers["x-request-id"] = rid
    return resp


def visitor(request: Request) -> str:
    return (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0]


@app.get("/health")
def health():
    return {"ok": True, "gateway": gateway.configured()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"title": domain.TITLE, "tagline": domain.TAGLINE, "design": domain.DESIGN,
            "criteria": [{"id": c.id, "label": c.label} for c in domain.CRITERIA],
            "notes": [{"id": k, "title": n["title"], "text": n["text"]} for k, n in domain.NOTES.items()]}


@app.post("/api/screen")
def screen_note(body: Note, request: Request):
    t0 = time.perf_counter()
    ex = extract(body.text, visitor(request), body.use_ai)
    result = screen(ex["fields"])
    ms = round((time.perf_counter() - t0) * 1000)
    STATS["extractions"][ex["source"]] += 1
    STATS["latency_ms"] = (STATS["latency_ms"] + [ms])[-200:]
    return {**ex, **result, "ms": ms}


@app.post("/api/confirm")
def confirm(body: Confirm, request: Request):
    """Re-extracts and re-screens server-side; the client's view of the decision is never trusted."""
    if not body.reviewer.strip():
        raise HTTPException(403, "a named reviewer must confirm")
    ex = extract(body.text, visitor(request), use_ai=False)
    result = screen(ex["fields"])
    if body.action == "enroll" and result["decision"] != "eligible":
        raise HTTPException(409, f"cannot enroll: the rules say {result['decision']}")
    prev = AUDIT[-1]["hash"] if AUDIT else "genesis"
    entry = {"action": body.action, "decision": result["decision"], "reviewer": body.reviewer.strip(), "prev": prev}
    entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()[:16]
    AUDIT.append(entry)
    del AUDIT[:-200]
    return {"audit": entry}


@app.get("/api/stats")
def stats():
    lat = sorted(STATS["latency_ms"])
    return {"requests": dict(STATS["requests"]), "extractions": dict(STATS["extractions"]),
            "screen_ms_p50": lat[len(lat) // 2] if lat else None, "screen_ms_max": lat[-1] if lat else None,
            "audit_entries": len(AUDIT)}


@app.get("/api/eval")
def eval_report():
    return evaluate.report()
