from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import apisurface, fleet, packaging, trust

app = FastAPI(title="Edge voice SDK release bench")
STATIC = Path(__file__).parent / "static"


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/config")
def config():
    return {
        "sdk": packaging.SDK_VERSION,
        "vendor_public_key": trust.public_hex(),
        "candidates": {k: v["label"] for k, v in apisurface.CANDIDATES.items()},
        "targets": {k: v["backends"] for k, v in packaging.TARGETS.items()},
        "rollouts": ["good", "tampered", "rogue", "old", "new-sdk"],
    }


@app.get("/api/surface")
def surface():
    return apisurface.BASE


@app.get("/api/compat/{candidate}")
def compat(candidate: str):
    c = apisurface.CANDIDATES.get(candidate)
    if not c:
        raise HTTPException(404, "unknown candidate")
    return apisurface.diff(apisurface.BASE, c["build"]())


class Session(BaseModel):
    calls: list[str]


@app.post("/api/session")
def session(body: Session):
    return {"steps": apisurface.run_session(body.calls[:40])}


@app.get("/api/package/{target}")
def package(target: str, perturb: bool = False):
    if target not in packaging.TARGETS:
        raise HTTPException(404, "unknown target")
    return {"repro": packaging.reproducibility(target, perturb), "sbom": packaging.sbom(target)}


class Backend(BaseModel):
    target: str
    available: list[str]


@app.post("/api/backend")
def backend(body: Backend):
    if body.target not in packaging.TARGETS:
        raise HTTPException(404, "unknown target")
    return packaging.pick_backend(body.target, body.available)


class Activate(BaseModel):
    device_id: str = "HH-001"
    days: int = 365
    tamper: str = "none"
    today: int = fleet.TODAY
    last_seen_day: int = fleet.TODAY


@app.post("/api/activate")
def activate(body: Activate):
    code = trust.activation_request(body.device_id, "n-1")
    lic = trust.issue_license(code, ["asr", "wake", "tts"], fleet.TODAY + body.days)
    if body.tamper == "extend":
        lic["doc"]["not_after_day"] += 3650
    elif body.tamper == "other-device":
        lic = trust.issue_license(trust.activation_request("HH-002", "n-1"), ["asr"], fleet.TODAY + body.days)
    return {"request_code": code, "license": lic, "check": trust.check_license(lic, body.device_id, body.today, body.last_seen_day)}


@app.get("/api/fleet")
def fleet_health():
    return {"today_day": fleet.TODAY, "devices": fleet.health()}


@app.get("/api/rollout/{variant}")
def rollout(variant: str):
    try:
        return fleet.rollout(variant)
    except ValueError:
        raise HTTPException(404, "unknown rollout") from None
