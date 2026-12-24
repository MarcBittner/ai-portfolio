import hashlib
import re
import secrets
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import sample
from .analyze import address_text, conduit_text, lookup, service_text
from .fortios import ChangeError, Config, apply_change
from .review import review, rollback

STATIC = Path(__file__).parent / "static"
MAX_BODY = 64_000
MAX_VISITORS = 200
COOKIE = "sample_firewall"

app = FastAPI(title="plant-firewall-conduit-check")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

lock = threading.Lock()
BASELINE = sample.baseline()
# Only visitors who applied a change have an entry. Memory only: a restart is a reset.
applied: OrderedDict[str, Config] = OrderedDict()

Change = Field(max_length=8000)


class CheckBody(BaseModel):
    change: str = Change


class ApplyBody(CheckBody):
    base_version: str = Field(max_length=40)


class LookupBody(CheckBody):
    src: str = Field(max_length=40)
    dst: str = Field(max_length=40)
    proto: Literal["tcp", "udp", "icmp"]
    port: int = Field(ge=0, le=65535)


@app.exception_handler(ChangeError)
def refused(_: Request, error: ChangeError):
    return JSONResponse({"detail": str(error)}, status_code=422)


FIELD_HELP = {
    "change": "The proposed change is longer than 8,000 characters. Check it in smaller parts.",
    "src": "Source IP is too long. Use an IPv4 address.",
    "dst": "Destination IP is too long. Use an IPv4 address.",
    "port": "Port must be a whole number from 0 to 65535.",
}


@app.exception_handler(RequestValidationError)
def invalid(_: Request, error: RequestValidationError):
    first = error.errors()[0]
    text = "The request could not be read."
    if first["type"] == "string_too_long" or first["loc"][-1] == "port":
        text = FIELD_HELP.get(first["loc"][-1], text)
    return JSONResponse({"detail": text}, status_code=422)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdecimal():
            return JSONResponse({"detail": "The request needs a length."}, status_code=411)
        if int(length[:12]) > MAX_BODY:
            return JSONResponse({"detail": "That is too much text for this demo."}, status_code=413)
    return await call_next(request)


def visitor(request: Request):
    value = request.cookies.get(COOKIE, "")
    return value if re.fullmatch(r"[A-Za-z0-9_-]{10,60}", value) else None


def running(request: Request) -> Config:
    return applied.get(visitor(request) or "", BASELINE)


def version(config: Config):
    """Same config, same version: a check stays valid exactly as long as the config it was made on."""
    return hashlib.sha256(repr(config).encode()).hexdigest()[:16]


def snapshot(config: Config):
    objects = [{"name": k, "value": address_text(v)} for k, v in config.addresses.items()]
    objects += [{"name": k, "value": ", ".join(v)} for k, v in config.addrgrps.items()]
    objects += [{"name": k, "value": service_text(v)} for k, v in config.services.items()]
    objects += [{"name": k, "value": ", ".join(v)} for k, v in config.servgrps.items()]
    return {
        "version": version(config),
        "policies": [
            {"id": p.id, "name": p.name, "srcintf": p.srcintf, "dstintf": p.dstintf, "srcaddr": p.srcaddr,
             "dstaddr": p.dstaddr, "service": p.service, "action": p.action, "status": p.status}
            for p in config.policies
        ],
        "objects": objects,
        "zones": [{"key": k, "label": z[0], "level": z[1], "interface": z[2], "subnet": address_text(z[3]), "shown": z[4]}
                  for k, z in sample.ZONES.items()],
        "conduits": [{"name": c[0], "from": c[1], "to": c[2], "text": conduit_text(c)} for c in sample.CONDUITS],
        "ticket": {k: sample.TICKET[k] for k in ("id", "title", "asks")},
        "drafts": sample.drafts(config),
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/api/state")
def get_state(request: Request, response: Response):
    if visitor(request) is None:
        response.set_cookie(COOKIE, secrets.token_urlsafe(16), httponly=True, samesite="lax")
    return snapshot(running(request))


@app.post("/api/check")
def check(body: CheckBody, request: Request):
    base = running(request)
    return {**review(base, body.change), "version": version(base)}


@app.post("/api/apply")
def apply(body: ApplyBody, request: Request):
    base = running(request)
    if body.base_version != version(base):
        raise HTTPException(409, "The sample firewall changed since you checked. Press Check change again.")
    report = review(base, body.change)
    if report["verdict"] != "PASS":
        raise HTTPException(409, f"The check says {report['verdict']}.")
    after = apply_change(base, body.change)
    who = visitor(request)
    with lock:
        # Two applies checked against the same config must not both win.
        if running(request) is not base:
            raise HTTPException(409, "The sample firewall changed since you checked. Press Check change again.")
        if who:
            applied[who] = after
            applied.move_to_end(who)
            while len(applied) > MAX_VISITORS:
                applied.popitem(last=False)
    return {**snapshot(after), "rollback": rollback(base, after)}


@app.post("/api/lookup")
def policy_lookup(body: LookupBody, request: Request):
    try:
        config = apply_change(running(request), body.change)
    except ChangeError as error:
        raise ChangeError(f"The proposed change cannot be read, {error}") from None
    return lookup(config, body.src.strip(), body.dst.strip(), body.proto, body.port)


@app.post("/api/reset")
def reset(request: Request):
    with lock:
        applied.pop(visitor(request) or "", None)
    return snapshot(BASELINE)
