import inspect
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import detections, engine, evaluate, gateway, telemetry, triage

app = FastAPI(title="Stolen token detection replay")
STATIC = Path(__file__).parent / "static"
# Per visitor, so one reviewer's merge or revoke never changes another's page.
STATE: OrderedDict[str, dict] = OrderedDict()


class Run(BaseModel):
    visitor: str
    offline: list[str] = []


class Tune(BaseModel):
    visitor: str
    change: str


class Session(BaseModel):
    visitor: str
    session: str
    use_model: bool = True


def _state(visitor: str) -> dict:
    s = STATE.setdefault(visitor[:64], {"applied": [], "revoked": {}, "audit": []})
    STATE.move_to_end(visitor[:64])
    while len(STATE) > 500:
        STATE.popitem(last=False)
    return s


def _known(session: str) -> None:
    if not engine.evidence(session):
        raise HTTPException(404, "unknown session")


@app.get("/health")
def health():
    return {"ok": True, "gateway_configured": gateway.available()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"events": telemetry.EVENTS, "sources": telemetry.SOURCES,
            "tunings": [{"id": k, "label": v["label"]} for k, v in engine.TUNINGS.items()],
            "detections": [{"id": d.RULE_ID, "severity": d.SEVERITY, "covers": d.COVERS, "misses": d.MISSES, "code": inspect.getsource(d)} for d in detections.ALL]}


@app.post("/api/replay")
def replay(body: Run):
    s = _state(body.visitor)
    offline = [x for x in body.offline if x in telemetry.SOURCES]
    return {**engine.replay(s["applied"], offline), "applied": s["applied"], "revoked": sorted(s["revoked"])}


@app.post("/api/gate")
def gate(body: Tune):
    if body.change not in engine.TUNINGS:
        raise HTTPException(404, "unknown change")
    return engine.gate(body.change, [c for c in _state(body.visitor)["applied"] if c != body.change])


@app.post("/api/merge")
def merge(body: Tune):
    s = _state(body.visitor)
    if body.change in s["applied"]:
        return {"applied": s["applied"]}
    res = gate(body)
    if not res["merge"]:
        raise HTTPException(409, "blocked: " + "; ".join(c["detail"] for c in res["checks"] if not c["ok"]))
    s["applied"].append(body.change)
    s["audit"].append(f"merged tuning change {body.change}")
    return {"applied": s["applied"]}


@app.post("/api/triage")
def run_triage(body: Session, request: Request):
    _known(body.session)
    fwd = request.headers.get("x-forwarded-for", "")
    ip = fwd.split(",")[-1].strip() or (request.client.host if request.client else "")
    return triage.triage(body.session, body.use_model, ip)


@app.post("/api/revoke")
def revoke(body: Session):
    _known(body.session)
    f = engine.facts(body.session)
    if not f["actions"]:
        raise HTTPException(409, "nothing to revoke: the evidence shows a benign network change")
    s = _state(body.visitor)
    if body.session not in s["revoked"]:
        s["revoked"][body.session] = f["actions"]
        s["audit"].append(f"analyst approved on {body.session}: {', '.join(f['actions'])} (simulated)")
    return {"done": f["actions"], "audit": s["audit"][-10:]}


@app.post("/api/attacker")
def attacker(body: Session):
    """The thief tries the token again."""
    _known(body.session)
    revoked = body.session in _state(body.visitor)["revoked"]
    return {"status": 401 if revoked else 200, "detail": "session revoked" if revoked else "request accepted: the stolen token still works"}


@app.post("/api/reset")
def reset(body: Run):
    STATE.pop(body.visitor[:64], None)
    return {"ok": True}


@app.get("/api/eval")
def eval_report():
    return evaluate.run()
