from __future__ import annotations

import base64
import binascii
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from isono_health import __version__, pipeline
from isono_health.pipeline import PipelineError, Sim

HERE = Path(__file__).parent
STATIC = HERE / "static"
MAX_SESSIONS = 200
SESSIONS: OrderedDict[str, Sim] = OrderedDict()

app = FastAPI(title="isono-health-demo", version=__version__)
if (STATIC / "js").is_dir():
    app.mount("/static/js", StaticFiles(directory=STATIC / "js"), name="js")


@app.exception_handler(PipelineError)
async def pipeline_error(_: Request, e: PipelineError):
    return JSONResponse({"error": e.message, **e.extra}, status_code=e.status)


def sim(key: str) -> Sim:
    key = (key or "default")[:64]
    if key not in SESSIONS:
        SESSIONS[key] = Sim()
        while len(SESSIONS) > MAX_SESSIONS:
            SESSIONS.popitem(last=False)
    SESSIONS.move_to_end(key)
    return SESSIONS[key]


def scan_row(s: dict) -> dict:
    return {
        "id": s["id"], "clinic": s["clinic"], "patient_id": s["patient_id"], "status": s["status"],
        "chunks_total": s["chunks_total"], "size_mb": s["size_mb"], "age_days": s["age_days"],
        "tier": pipeline.tier_for_age(s["age_days"]), "stages": s["stages"], "last_error": s["last_error"],
        "attempts": s["attempts"], "cost_per_scan_month": Sim.cost(s),
    }


class OnlineReq(BaseModel):
    online: bool


class FaultReq(BaseModel):
    fault: str | None = None


class BeginReq(BaseModel):
    scan_id: str
    clinic: str
    chunks_total: int
    checksum: str


class ChunkReq(BaseModel):
    data_b64: str
    sha256: str


class CompleteReq(BaseModel):
    checksum: str


FAULTS = {None, "offline_mid_upload", "corrupt_chunk", "corrupt_always", "duplicate"}


@app.get("/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(x_session: str = Header(default="")):
    s = sim(x_session)
    return {
        "now": s.now(),
        "clinics": s.clinics,
        "scans": [scan_row(v) for v in s.scans.values()],
        "scan_count": s.scan_count(),
        "dead_letter": list(s.dlq),
        "duplicates_ignored": s.duplicates_ignored,
        "events": s.events[-60:],
        "slo": s.slo_view(),
        "users": pipeline.USERS,
        "constants": {
            "chunk_bytes": pipeline.CHUNK_BYTES, "max_attempts": pipeline.MAX_ATTEMPTS,
            "backoff_s": pipeline.BACKOFF_S, "stages": pipeline.STAGES,
            "tier_rate_usd_gb_month": pipeline.TIER_RATE, "tier_load_ms": pipeline.TIER_LOAD_MS,
            "cache_hit_ms": pipeline.CACHE_HIT_MS,
        },
    }


@app.post("/api/reset")
def reset(x_session: str = Header(default="")):
    SESSIONS.pop((x_session or "default")[:64], None)
    return {"ok": True}


@app.get("/api/scans/{scan_id}")
def scan_detail(scan_id: str, x_session: str = Header(default="")):
    s = sim(x_session)
    scan = s.get(scan_id)
    return {
        **scan_row(scan), "deid": scan["deid"], "checksum": scan["checksum"],
        "chunks_stored": sorted(s.chunks.get(scan_id, {})),
        "events": [e for e in s.events if e["scan"] == scan_id],
    }


@app.post("/api/clinics/{clinic}/online")
def clinic_online(clinic: str, req: OnlineReq, x_session: str = Header(default="")):
    return sim(x_session).set_online(clinic, req.online)


@app.post("/api/clinics/{clinic}/scan")
def clinic_scan(clinic: str, req: FaultReq, x_session: str = Header(default="")):
    if req.fault not in FAULTS:
        return JSONResponse({"error": f"unknown fault {req.fault}"}, status_code=422)
    s = sim(x_session)
    r = s.new_device_scan(clinic, req.fault)
    return {**r, "scan": scan_row(r["scan"]), "scan_count": s.scan_count()}


@app.post("/api/scans/{scan_id}/requeue")
def requeue(scan_id: str, x_user: str = Header(default=""), x_session: str = Header(default="")):
    s = sim(x_session)
    ok, why = pipeline.authorize(x_user, "manage_uploads")
    if not ok:
        s.log_audit(x_user, "manage_uploads", scan_id, "deny", why)
        return JSONResponse({"error": why}, status_code=403)
    r = s.requeue(scan_id)
    s.log_audit(x_user, "manage_uploads", scan_id, "allow", "requeued")
    return {**r, "scan": scan_row(r["scan"])}


@app.post("/api/uploads")
def upload_begin(req: BeginReq, x_session: str = Header(default="")):
    scan, created = sim(x_session).begin(req.scan_id, req.clinic, req.chunks_total, req.checksum)
    return {"created": created, "scan": scan_row(scan)}


@app.get("/api/uploads/{scan_id}")
def upload_status(scan_id: str, x_session: str = Header(default="")):
    s = sim(x_session)
    s.get(scan_id)
    return {"received": sorted(s.chunks.get(scan_id, {})), "next_chunk": s.next_missing(scan_id)}


@app.put("/api/uploads/{scan_id}/chunks/{idx}")
def upload_chunk(scan_id: str, idx: int, req: ChunkReq, x_session: str = Header(default="")):
    try:
        data = base64.b64decode(req.data_b64, validate=True)
    except (binascii.Error, ValueError):
        return JSONResponse({"error": "data_b64 is not base64"}, status_code=422)
    return sim(x_session).put_chunk(scan_id, idx, data, req.sha256)


@app.post("/api/uploads/{scan_id}/complete")
def upload_complete(scan_id: str, req: CompleteReq, x_session: str = Header(default="")):
    s = sim(x_session)
    r = s.complete(scan_id, req.checksum)
    return {"duplicate": r["duplicate"], "scan": scan_row(r["scan"]), "scan_count": s.scan_count()}


@app.get("/api/scans/{scan_id}/view")
def view(scan_id: str, x_user: str = Header(default="dr.lindqvist"), x_session: str = Header(default="")):
    return sim(x_session).view(x_user, scan_id)


@app.get("/api/audit")
def audit(x_user: str = Header(default="dr.lindqvist"), x_session: str = Header(default="")):
    s = sim(x_session)
    ok, why = pipeline.authorize(x_user, "view_audit")
    if not ok:
        s.log_audit(x_user, "view_audit", "audit log", "deny", why)
        return JSONResponse({"error": why}, status_code=403)
    return {"rows": s.audit[-80:][::-1], "total": len(s.audit)}


@app.post("/api/role-test")
def role_test(x_session: str = Header(default="")):
    rows = sim(x_session).role_matrix()
    front = [r for r in rows if r["role"] == "front_desk" and r["action"] == "view_image"]
    return {"rows": rows, "front_desk_denied": all(not r["allowed"] for r in front), "front_desk_evidence": front}


@app.get("/api/models")
def models(x_session: str = Header(default="")):
    m = sim(x_session).models
    return {k: v for k, v in m.items() if not k.startswith("_")}


@app.post("/api/models/{version}/evaluate")
def evaluate(version: str, x_session: str = Header(default="")):
    return sim(x_session).evaluate(version)


@app.post("/api/models/{version}/promote")
def promote(version: str, x_user: str = Header(default="dr.lindqvist"), x_session: str = Header(default="")):
    return sim(x_session).promote(x_user, version)


@app.get("/api/terraform")
def terraform():
    return PlainTextResponse((HERE / "infra" / "main.tf").read_text())
