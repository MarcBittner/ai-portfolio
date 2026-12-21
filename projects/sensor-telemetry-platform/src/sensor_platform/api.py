from __future__ import annotations

import hashlib
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import audit, explain, llm, planreview, platform_review, telemetry

app = FastAPI(title="sensor-telemetry-platform", version="0.1.0")
STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 8
_sessions: OrderedDict[str, dict[str, Any]] = OrderedDict()
ROLES = {"analyst", "partner", "admin"}


def _session(sid: str) -> dict[str, Any]:
    s = _sessions.get(sid)
    if s is None:
        s = {"store": telemetry.TelemetryStore(), "audit": audit.AuditLog(),
             "applied": [], "approved": []}
        _sessions[sid] = s
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return s


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def pseudonym(device_id: str) -> str:
    return "PT-" + hashlib.sha256(("field-telemetry:" + device_id).encode()).hexdigest()[:6].upper()


def _platform_state(s: dict[str, Any]) -> dict[str, Any]:
    state = platform_review.seed_state()
    for cid in s["applied"]:
        state = platform_review.apply_change(state, cid)
    return state


def _find_change(state: dict[str, Any], change_id: str) -> dict[str, Any]:
    for f in platform_review.findings(state):
        if f["id"] == change_id:
            return f
        alt = f.get("alternative")
        if alt and alt["id"] == change_id:
            return {**f, "id": alt["id"], "title": alt["label"], "rationale": alt["rationale"],
                    "diff": alt["diff"], "blast": alt["blast"], "alternative": None}
    raise HTTPException(404, "that change is not currently proposed")


def _block_reason(rec: dict[str, Any]) -> str:
    return "; ".join(c["detail"] for c in rec["blast"]["checks"] if not c["ok"])


class SessionReq(BaseModel):
    session: str = Field(default="anon", max_length=64)


class SimReq(SessionReq):
    seed: int = Field(default=7, ge=1, le=100000)


class IngestReq(SessionReq):
    events: list[dict[str, Any]] = Field(default_factory=list, max_length=6000)


class QueryReq(SessionReq):
    device_id: str = Field(max_length=64)
    metric: str = Field(max_length=64)
    bucket: str = Field(default="raw", max_length=8)
    role: str = Field(default="analyst", max_length=16)
    start: float | None = None
    end: float | None = None


class RetentionPreviewReq(SessionReq):
    raw_days: int = Field(ge=1, le=3650)
    hourly_days: int = Field(ge=1, le=3650)
    daily_days: int = Field(ge=1, le=3650)


class RetentionReq(RetentionPreviewReq):
    role: str = Field(default="admin", max_length=16)


class ChangeReq(SessionReq):
    change: str = Field(max_length=120)
    use_llm: bool = False


class ReviewReq(SessionReq):
    sample: str | None = Field(default=None, max_length=60)
    plan: str = Field(default="", max_length=30000)
    use_llm: bool = False


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.post("/api/simulate")
def simulate(req: SimReq) -> dict[str, Any]:
    s = _session(req.session)
    store = telemetry.TelemetryStore()
    s["store"] = store
    now = time.time()
    events = telemetry.simulate_traffic(seed=req.seed, now=now)
    receipt = store.ingest(events, now=now)
    s["audit"].append(
        "fleet burst ingested", f"seed={req.seed}",
        f"accepted={receipt['accepted_events']}, duplicates={receipt['duplicate_events']}, "
        f"quarantined={receipt['quarantined_events']}, readings={receipt['readings_stored']}",
    )
    return {"receipt": receipt, "fleet": store.fleet(), "slo": store.slo(), "policy": store.policy}


@app.post("/api/ingest")
def ingest(req: IngestReq) -> dict[str, Any]:
    s = _session(req.session)
    if not req.events:
        raise HTTPException(400, "events must not be empty")
    now = time.time()
    receipt = s["store"].ingest(req.events, now=now)
    s["audit"].append(
        "batch ingested", "manual",
        f"events={receipt['total_events']}, accepted={receipt['accepted_events']}, "
        f"quarantined={receipt['quarantined_events']}",
    )
    return {"receipt": receipt, "slo": s["store"].slo()}


@app.get("/api/fleet")
def fleet(session: str = "anon") -> dict[str, Any]:
    s = _session(session)
    store = s["store"]
    return {
        "fleet": store.fleet(), "slo": store.slo(), "policy": store.policy,
        "receipt": store.last_receipt, "dlq_tail": store.dlq_tail,
        "metrics": [{"key": k, **v} for k, v in telemetry.METRICS.items()],
        "buckets": list(telemetry.BUCKETS),
        "pseudonyms": {d: pseudonym(d) for d in sorted(store.devices)},
    }


@app.post("/api/timeseries")
def timeseries(req: QueryReq) -> dict[str, Any]:
    s = _session(req.session)
    log: audit.AuditLog = s["audit"]
    if req.role not in ROLES:
        raise HTTPException(400, "unknown role")
    if req.metric not in telemetry.METRICS:
        raise HTTPException(400, "unknown metric")
    if req.bucket not in telemetry.BUCKETS:
        raise HTTPException(400, "bucket must be raw, 1h or 1d")
    if req.role == "partner" and req.bucket != "1d":
        log.append("refused", f"{pseudonym(req.device_id)}/{req.metric}/{req.bucket}",
                   "partner scope is limited to the 1d daily aggregate bucket")
        raise HTTPException(403, "partner scope is limited to the 1d daily aggregate bucket")
    try:
        res = s["store"].query(req.device_id, req.metric, req.bucket, req.start, req.end)
    except KeyError as e:
        raise HTTPException(400, str(e)) from None
    shown = pseudonym(req.device_id) if req.role == "partner" else req.device_id
    res["device_id"] = shown
    res["role"] = req.role
    res["retention"] = s["store"].policy
    log.append("query", f"{shown}/{req.metric}/{req.bucket}",
               f"role={req.role}, points={res['summary']['points']}, buckets={res['summary']['buckets']}")
    return res


@app.post("/api/export")
def export(req: QueryReq) -> dict[str, Any]:
    s = _session(req.session)
    log: audit.AuditLog = s["audit"]
    if req.role not in ROLES:
        raise HTTPException(400, "unknown role")
    if req.role == "partner":
        log.append("refused", f"{pseudonym(req.device_id)}/{req.metric}/{req.bucket}",
                   "partner scope cannot export rows")
        raise HTTPException(403, "partner scope cannot export rows")
    if req.metric not in telemetry.METRICS or req.bucket not in telemetry.BUCKETS:
        raise HTTPException(400, "unknown metric or bucket")
    try:
        res = s["store"].query(req.device_id, req.metric, req.bucket, req.start, req.end)
    except KeyError as e:
        raise HTTPException(400, str(e)) from None
    lines = ["ts,count,min,max,avg"] + [
        f"{r['t']},{r['count']},{r['min']},{r['max']},{r['avg']}" for r in res["series"]
    ]
    log.append("export", f"{req.device_id}/{req.metric}/{req.bucket}",
               f"role={req.role}, rows={len(res['series'])}")
    return {"filename": f"{req.device_id}-{req.metric}-{req.bucket}.csv",
            "rows": len(res["series"]), "csv": "\n".join(lines) + "\n"}


@app.post("/api/retention/preview")
def retention_preview(req: RetentionPreviewReq) -> dict[str, Any]:
    s = _session(req.session)
    store = s["store"]
    try:
        out = store.preview_retention(req.raw_days, req.hourly_days, req.daily_days)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    out["current_policy"] = store.policy
    return out


@app.post("/api/retention/apply")
def retention_apply(req: RetentionReq) -> dict[str, Any]:
    s = _session(req.session)
    log: audit.AuditLog = s["audit"]
    if req.role != "admin":
        log.append("refused", "retention change",
                   f"role={req.role} cannot change retention (admin required)")
        raise HTTPException(403, "admin role required to change retention")
    store = s["store"]
    try:
        res = store.apply_retention(req.raw_days, req.hourly_days, req.daily_days)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    log.append("retention applied", f"{req.raw_days}/{req.hourly_days}/{req.daily_days}",
               f"dropped raw={res['dropped']['raw']}, hourly={res['dropped']['hourly']}, "
               f"daily={res['dropped']['daily']}")
    res["tiers"] = store.tier_counts()
    res["slo"] = store.slo()
    return res


@app.get("/api/platform")
def platform(session: str = "anon") -> dict[str, Any]:
    s = _session(session)
    state = _platform_state(s)
    return {"summary": platform_review.summary(state), "controls": platform_review.controls(state),
            "terraform": platform_review.hcl(state), "applied": s["applied"]}


@app.post("/api/platform/analyze")
def platform_analyze(req: SessionReq) -> dict[str, Any]:
    s = _session(req.session)
    state = _platform_state(s)
    return {"findings": platform_review.findings(state), "summary": platform_review.summary(state)}


@app.post("/api/platform/explain")
def platform_explain(req: ChangeReq, request: Request) -> dict[str, Any]:
    s = _session(req.session)
    rec = _find_change(_platform_state(s), req.change)
    return explain.explain(rec, req.use_llm, _visitor(request))


@app.post("/api/platform/approve")
def platform_approve(req: ChangeReq) -> dict[str, Any]:
    s = _session(req.session)
    rec = _find_change(_platform_state(s), req.change)
    if rec["blast"]["blocked"]:
        why = _block_reason(rec)
        s["audit"].append("refused", req.change, f"blocked by blast-radius check: {why}")
        raise HTTPException(422, f"blocked by blast-radius check: {why}")
    if req.change not in s["approved"]:
        s["approved"].append(req.change)
    entry = s["audit"].append("approved", req.change, "approved by reviewer")
    return {"approved": True, "audit": entry}


@app.post("/api/platform/apply")
def platform_apply(req: ChangeReq) -> dict[str, Any]:
    s = _session(req.session)
    state = _platform_state(s)
    if req.change not in s["approved"]:
        s["audit"].append("refused", req.change, "apply attempted without approval")
        raise HTTPException(409, "approval required before apply")
    rec = _find_change(state, req.change)
    s["approved"].remove(req.change)
    if rec["blast"]["blocked"]:
        why = _block_reason(rec)
        s["audit"].append("refused", req.change, f"blocked by blast-radius check: {why}")
        raise HTTPException(422, f"blocked by blast-radius check: {why}")
    after_state = platform_review.apply_change(state, req.change)
    b, a = platform_review.summary(state), platform_review.summary(after_state)
    s["applied"].append(req.change)
    entry = s["audit"].append(
        "applied (simulated)", req.change,
        f"{rec['title']}: controls {b['controls_ok']} to {a['controls_ok']}, "
        f"open findings {b['open_findings']} to {a['open_findings']}",
    )
    return {"applied": s["applied"], "before": b, "after": a, "audit": entry,
            "controls": platform_review.controls(after_state),
            "terraform": platform_review.hcl(after_state)}


@app.get("/api/pipeline/samples")
def pipeline_samples() -> dict[str, Any]:
    return {"samples": planreview.SAMPLES}


@app.post("/api/pipeline/review")
def pipeline_review(req: ReviewReq, request: Request) -> dict[str, Any]:
    s = _session(req.session)
    plan = req.plan
    label = "pasted plan"
    if req.sample:
        smp = planreview.SAMPLES.get(req.sample)
        if smp is None:
            raise HTTPException(404, "unknown sample plan")
        plan = smp["plan"]
        label = req.sample
    if not plan.strip():
        raise HTTPException(400, "give a plan or pick a sample")
    r = planreview.review(plan)
    s["audit"].append("release reviewed", label,
                      f"verdict={r['verdict']}, rules={','.join(r['rules']) or 'none'}")
    return {**r, "explanation": explain.explain_review(r, req.use_llm, _visitor(request))}


@app.get("/api/audit")
def audit_get(session: str = "anon") -> dict[str, Any]:
    s = _session(session)
    return {"entries": s["audit"].view(), "verify": s["audit"].verify()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
