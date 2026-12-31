import re
from collections import OrderedDict
from pathlib import Path

from fastapi import Body, FastAPI, Header
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import agent, mcp, policy, systems
from .desk import Desk, Refused

WEB = Path(__file__).parent / "web"
MAX_DESKS = 300
app = FastAPI(title="UM agent go-live desk", docs_url=None, redoc_url=None)
_desks: "OrderedDict[str, Desk]" = OrderedDict()


def desk(x_desk):
    if not re.fullmatch(r"[A-Za-z0-9-]{8,40}", x_desk or ""):
        raise Refused(422, "X-Desk: send a random id of 8 to 40 letters, digits or dashes")
    d = _desks.setdefault(x_desk, Desk())
    _desks.move_to_end(x_desk)
    while len(_desks) > MAX_DESKS:
        _desks.popitem(last=False)
    return d


def text(body, key, limit=500):
    value = body.get(key, "")
    if not isinstance(value, str) or len(value) > limit:
        raise Refused(422, f"{key}: must be text of at most {limit} characters")
    return value


@app.exception_handler(Refused)
def refused(_, exc):
    return JSONResponse({"error": str(exc)}, status_code=exc.status)


@app.get("/health")
def health_check():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/state")
def state(x_desk: str = Header(None)):
    d = desk(x_desk)
    return {
        "queue": d.queue(), "health": d.health(), "audit": d.audit[-25:][::-1],
        "down": sorted(d.down), "evaluated": d.evaluated, "previous": d.previous, "versions": agent.VERSIONS,
        "systems": [{"id": k, "label": v, "released": list(systems.ALLOWED[k])} for k, v in systems.LABELS.items()],
        "policies": [{k: s[k] for k in ("id", "title", "status", "text")} for s in policy.SECTIONS],
    }


@app.get("/api/request/{rid}")
def request_detail(rid: str, x_desk: str = Header(None)):
    d = desk(x_desk)
    case = d._case(rid)
    return {"note": case["ehr"]["note"], "run": d.runs.get(rid), "decision": d.decisions.get(rid),
            "write": d.write_state(rid)}


@app.post("/api/run")
def run(body: dict = Body(...), x_desk: str = Header(None)):
    return desk(x_desk).run(text(body, "request_id"))


@app.post("/api/decide")
def decide(body: dict = Body(...), x_desk: str = Header(None)):
    return desk(x_desk).decide(*(text(body, k) for k in ("request_id", "role", "action", "reason")))


@app.post("/api/outage")
def outage(body: dict = Body(...), x_desk: str = Header(None)):
    desk(x_desk).set_down(text(body, "system"), body.get("down") is True)
    return {"ok": True}


@app.post("/api/evaluate")
def evaluate(body: dict = Body(...), x_desk: str = Header(None)):
    return desk(x_desk).evaluate(text(body, "version"))


@app.post("/api/golive")
def golive(body: dict = Body(...), x_desk: str = Header(None)):
    desk(x_desk).go_live(text(body, "version"))
    return {"ok": True}


@app.post("/api/rollback")
def rollback(x_desk: str = Header(None)):
    desk(x_desk).rollback()
    return {"ok": True}


@app.post("/api/reset")
def reset(x_desk: str = Header(None)):
    desk(x_desk)
    _desks[x_desk] = Desk()
    return {"ok": True}


@app.post("/mcp")
def mcp_endpoint(body: dict = Body(...), x_desk: str = Header(None)):
    return mcp.handle(desk(x_desk) if x_desk else Desk(), body)


app.mount("/static", StaticFiles(directory=WEB), name="static")
