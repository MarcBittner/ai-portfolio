import json
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse

from . import core
from .data import DECLARED, LIVE, OPTIONS, SERVERS

app = FastAPI(title="Estate takeover desk", docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9.-]{0,39}")
MAX_BODY, MAX_SERVERS = 65536, 40


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE.read_text()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {"servers": SERVERS, "live": LIVE, "declared": DECLARED, "options": OPTIONS,
            "os": list(core.OLD_OS), "roles": list(core.TARGETS)}


def _bad(text):
    raise HTTPException(422, text)


def _days(s, key, optional):
    v = s.get(key)
    if v is None and optional:
        return None
    if type(v) is not int or not 0 <= v <= 100000:
        _bad(f"{s['name']}: {key} must be a whole number of days, 0 to 100000")
    return v


def _server(s):
    if not isinstance(s, dict) or not isinstance(s.get("name"), str) or not NAME.fullmatch(s["name"]):
        _bad("name must be 1 to 40 letters, digits, dots or dashes")
    if s.get("os") not in list(core.OLD_OS) or s.get("role") not in list(core.TARGETS):
        _bad(f"{s['name']}: os or role is not one of the offered choices")
    dep = s.get("depends")
    if not isinstance(dep, list) or len(dep) > MAX_SERVERS or not all(isinstance(d, str) and NAME.fullmatch(d) for d in dep):
        _bad(f"{s['name']}: depends must be a list of server names")
    out = {k: s[k] for k in ("name", "os", "role", "depends")}
    out |= {k: s.get(k) is True for k in ("admin_open", "documented", "rollback", "in_azure")}
    out |= {"restore_days": _days(s, "restore_days", True), "cert_days": _days(s, "cert_days", True),
            "patch_days": _days(s, "patch_days", False)}
    return out


@app.post("/api/plan")
async def plan(request: Request):
    raw = b""
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BODY:
            raise HTTPException(413, "request too large")
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        _bad("the request is not JSON")
    servers = body.get("servers") if isinstance(body, dict) else None
    if not isinstance(servers, list) or not 1 <= len(servers) <= MAX_SERVERS:
        _bad(f"servers must be a list of 1 to {MAX_SERVERS}")
    servers = [_server(s) for s in servers]
    if len({s["name"] for s in servers}) != len(servers):
        _bad("two servers have the same name")
    live = body.get("live", LIVE)
    if not isinstance(live, dict) or not all(
            isinstance(v, dict) and all(isinstance(x, str) and len(x) <= 80 for x in v.values()) for v in live.values()):
        _bad("live must map each resource to its settings")
    return core.plan(servers) | {"terraform": core.terraform(servers), "drift": core.drift(DECLARED, live)}
