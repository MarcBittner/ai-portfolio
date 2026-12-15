from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from . import ct
from . import fixtures as fx
from .service import STATUSES, store

app = FastAPI(title="Exposure briefing (synthetic demo)")
INDEX = Path(__file__).parent / "static" / "index.html"


class StatusBody(BaseModel):
    status: str


class ClaimBody(BaseModel):
    owner: str


class ScanBody(BaseModel):
    domain: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "hosts": len(store.hosts), "findings": len(store.findings)}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return INDEX.read_text()


@app.get("/api/brief")
def brief() -> dict:
    return store.brief()


@app.get("/api/assets")
def assets(view: str = "all") -> dict:
    hosts = list(store.hosts.values())
    if view == "expiring":
        hosts = sorted((h for h in hosts if h["cert_days_left"] <= 30), key=lambda h: h["cert_days_left"])
    elif view == "forgotten":
        hosts = [h for h in hosts if h["forgotten"]]
    elif view != "all":
        raise HTTPException(422, "view must be all, expiring or forgotten")
    return {"view": view, "count": len(hosts), "assets": hosts}


@app.get("/api/credentials")
def credentials() -> dict:
    rows = list(store.creds.values())
    return {
        "hits": len(rows), "accounts": len({c["account"] for c in rows}),
        "pending_reset": sum(not c["reset"] for c in rows), "credentials": rows,
    }


@app.get("/api/findings")
def findings() -> dict:
    order = {"critical": 0, "high": 1, "medium": 2}
    rows = sorted(store.findings.values(), key=lambda f: (order[f["severity"]], f["id"]))
    return {
        "mapping_note": "Demo mapping to SOC 2 trust-services criteria. Illustrative only; no certification is claimed.",
        "findings": rows,
    }


@app.get("/api/cto")
def cto() -> dict:
    return store.cto()


@app.post("/api/findings/{fid}/status")
def set_status(fid: str, body: StatusBody) -> dict:
    if fid not in store.findings:
        raise HTTPException(404, "unknown finding")
    if body.status not in STATUSES:
        raise HTTPException(422, f"status must be one of {', '.join(STATUSES)}")
    with store.lock:
        return store.set_status(fid, body.status)


@app.post("/api/assets/{name}/claim")
def claim(name: str, body: ClaimBody) -> dict:
    if name not in store.hosts:
        raise HTTPException(404, "unknown host")
    owner = body.owner.strip()
    if not owner or len(owner) > 40:
        raise HTTPException(422, "owner must be 1-40 characters")
    with store.lock:
        return store.claim_host(name, owner)


@app.post("/api/credentials/{cid}/reset")
def reset_cred(cid: str) -> dict:
    if cid not in store.creds:
        raise HTTPException(404, "unknown credential hit")
    with store.lock:
        return store.reset_credential(cid)


@app.post("/api/reset")
def reset() -> dict:
    with store.lock:
        store.reset()
    return {"status": "reset", "score": store.score()}


@app.post("/api/scan-own")
def scan_own(body: ScanBody) -> dict:
    if not ct.enabled():
        raise HTTPException(403, "Live scanning is switched off on this demo host. The brief runs on synthetic data only.")
    d = body.domain.strip().lower()
    if not ct.valid_domain(d):
        raise HTTPException(422, "enter a registrable domain you own")
    try:
        names = ct.subdomains(d)
    except Exception as e:
        raise HTTPException(502, f"certificate-log lookup failed: {type(e).__name__}") from e
    return {"domain": d, "source": "passive certificate-transparency logs", "count": len(names), "hosts": names[:200]}


@app.get("/api/meta")
def meta() -> dict:
    return {"domain": fx.DOMAIN, "live_scan": ct.enabled()}
