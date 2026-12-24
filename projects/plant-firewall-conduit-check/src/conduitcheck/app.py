import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import sample
from .analyze import lookup
from .fortios import ChangeError, apply_change
from .review import review, rollback

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="plant-firewall-conduit-check")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

lock = threading.Lock()
# The one shared "firewall". Kept in memory only: a restart is a reset.
state = {"config": sample.baseline(), "version": 1}

Change = Field(max_length=8000)


class CheckBody(BaseModel):
    change: str = Change


class ApplyBody(CheckBody):
    base_version: int


class LookupBody(CheckBody):
    src: str = Field(max_length=40)
    dst: str = Field(max_length=40)
    proto: Literal["tcp", "udp", "icmp"]
    port: int = Field(ge=0, le=65535)


@app.exception_handler(ChangeError)
def refused(_: Request, error: ChangeError):
    return JSONResponse({"detail": str(error)}, status_code=422)


def snapshot():
    config = state["config"]
    return {
        "version": state["version"],
        "policies": [
            {"id": p.id, "name": p.name, "srcintf": p.srcintf, "dstintf": p.dstintf, "srcaddr": p.srcaddr,
             "dstaddr": p.dstaddr, "service": p.service, "action": p.action}
            for p in config.policies
        ],
        "addresses": sample.HOSTS,
        "zones": [{"key": k, "label": z[0], "level": z[1], "interface": z[2]} for k, z in sample.ZONES.items()],
        "conduits": [{"name": c[0], "from": c[1], "to": c[2], "services": c[6]} for c in sample.CONDUITS],
        "ticket": {k: sample.TICKET[k] for k in ("id", "title", "asks")},
        "drafts": sample.DRAFTS,
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def get_state():
    with lock:
        return snapshot()


@app.post("/api/check")
def check(body: CheckBody):
    with lock:
        base, version = state["config"], state["version"]
    return {**review(base, body.change), "version": version}


@app.post("/api/apply")
def apply(body: ApplyBody):
    with lock:
        if body.base_version != state["version"]:
            raise HTTPException(409, "The firewall config changed since you checked. Check the change again.")
        base = state["config"]
        report = review(base, body.change)
        if report["verdict"] != "PASS":
            raise HTTPException(409, f"Not applied: the check says {report['verdict']}.")
        after = apply_change(base, body.change)
        state.update(config=after, version=state["version"] + 1)
        return {**snapshot(), "rollback": rollback(base, after)}


@app.post("/api/lookup")
def policy_lookup(body: LookupBody):
    with lock:
        base = state["config"]
    return lookup(apply_change(base, body.change), body.src, body.dst, body.proto, body.port)


@app.post("/api/reset")
def reset():
    # The version only goes up, so a page checked before the reset cannot apply afterwards.
    with lock:
        state.update(config=sample.baseline(), version=state["version"] + 1)
        return snapshot()
