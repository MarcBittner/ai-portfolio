from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import fabric as f

app = FastAPI(title="SD-Access Reachability Desk", docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


class Ask(BaseModel):
    src: str
    dst: str
    size: int = Field(600, ge=64, le=9000)
    changes: list[str] = Field(default_factory=list, max_length=20)
    ticket: str | None = None


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/world")
def world() -> dict:
    return {"endpoints": {k: v["label"] for k, v in f.ENDPOINTS.items()}, "tickets": f.TICKETS,
                "changes": {k: {"title": v[0], "commands": v[1]} for k, v in f.CHANGES.items()}}


@app.post("/api/trace")
def trace(q: Ask) -> dict:
    if q.src not in f.ENDPOINTS:
        raise HTTPException(422, "src: unknown endpoint")
    if q.dst not in f.ENDPOINTS or q.dst == q.src:
        raise HTTPException(422, "dst: pick a different, known endpoint")
    if bad := [c for c in q.changes if c not in f.CHANGES]:
        raise HTTPException(422, f"changes: unknown change {bad[0][:40]}")
    s = f.state_after(q.changes)
    out = f.trace(s, q.src, q.dst, q.size)
    out["guardrails"] = f.guardrails(s)
    t = next((t for t in f.TICKETS if t["id"] == q.ticket), None)
    out["report"] = f.report(t, q.changes) if t else None
    return out
