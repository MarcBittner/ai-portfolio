from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import agent, evals, llm
from .data import MEMBERS, TENANTS

app = FastAPI(title="Member care action desk")
STATIC = Path(__file__).parent / "static"
QUEUE: dict[str, dict] = {}
AUDIT: list[dict] = []
RUNS: list[dict] = []


class RunIn(BaseModel):
    tenant: str
    member: str
    hour: int = Field(11, ge=0, le=23)
    bundle: dict | None = None


class DecideIn(BaseModel):
    tenant: str
    approve: bool
    reviewer: str = Field("reviewer", max_length=60)


def _log(tenant: str, event: str, detail: str) -> None:
    AUDIT.append({"at": time.strftime("%H:%M:%S", time.gmtime()), "tenant": tenant, "event": event, "detail": detail})
    del AUDIT[:-200]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/tenants")
def tenants() -> list[dict]:
    return [{"id": t, **cfg, "members": [{"id": m["id"], "label": m["label"]} for m in MEMBERS.values() if m["tenant"] == t]} for t, cfg in TENANTS.items()]


@app.get("/api/members/{member_id}")
def member(member_id: str, tenant: str) -> dict:
    m = MEMBERS.get(member_id)
    if not m or m["tenant"] != tenant:
        raise HTTPException(404, "no such member in this plan")
    return m["bundle"]


@app.post("/api/run")
def run(body: RunIn, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    start = time.perf_counter()
    try:
        out = agent.run(body.member, body.tenant, body.hour, visitor, bundle=body.bundle)
    except KeyError:
        raise HTTPException(404, "no such member in this plan") from None
    except (TypeError, ValueError, AttributeError, IndexError):
        raise HTTPException(422, "the bundle passes the field checks but its nested values have the wrong shape") from None
    RUNS.append({"tenant": body.tenant, "ms": round((time.perf_counter() - start) * 1000), "decisions": [a["decision"] for a in out["actions"]], "rejected": out["status"] == "rejected",
                 "model_rejected": sum(bool(a["rejected_model_text"]) for a in out["actions"])})
    del RUNS[:-500]
    _log(body.tenant, "run", f"{body.member}: {out['status']}, {len(out['actions'])} proposed action(s)")
    for a in out["actions"]:
        key = f"{body.tenant}:{a['id']}"
        QUEUE.pop(key, None)
        if a["decision"] == "needs_review":
            QUEUE[key] = a
        elif a["decision"] == "auto_approved":
            _log(body.tenant, "executed (simulated)", f"{a['tool']} for {a['id']} by plan auto-approve rule")
        else:
            _log(body.tenant, "blocked", f"{a['id']}: {', '.join(c['name'] for c in a['checks'] if not c['ok'])}")
    return out


@app.post("/api/actions/{action_id}/decide")
def decide(action_id: str, body: DecideIn) -> dict:
    action = QUEUE.pop(f"{body.tenant}:{action_id}", None)
    if action is None:
        raise HTTPException(409, "not waiting for review (blocked, already decided, or another plan's)")
    status = "executed (simulated)" if body.approve else "rejected by reviewer"
    _log(body.tenant, status, f"{action['tool']} for {action_id}, reviewer {body.reviewer}")
    return {"status": status}


@app.get("/api/ops")
def ops(tenant: str) -> dict:
    runs = [r for r in RUNS if r["tenant"] == tenant]
    decisions = [d for r in runs for d in r["decisions"]]
    ms = sorted(r["ms"] for r in runs)
    return {"runs": len(runs), "median_ms": ms[len(ms) // 2] if ms else None, "bundles_rejected": sum(r["rejected"] for r in runs), "model_drafts_rejected": sum(r["model_rejected"] for r in runs),
            "decisions": {d: decisions.count(d) for d in ("needs_review", "auto_approved", "blocked")}, "audit": [a for a in AUDIT if a["tenant"] == tenant][-12:][::-1]}


@app.get("/api/gate/{candidate}")
def gate(candidate: str) -> dict:
    if candidate not in evals.CANDIDATES:
        raise HTTPException(404, "unknown candidate")
    return evals.gate(candidate)
