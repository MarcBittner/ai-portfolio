import os
import secrets
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import auth, policy
from .audit import Audit
from .hub import Hub

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Home procedure guidance relay")
audit = Audit(os.environ.get("RELAY_DB", ":memory:"))
hub = Hub()
SESSIONS: dict[str, dict] = {}
MAX_SESSIONS = 200


class NewSession(BaseModel):
    procedure: str = "Self-injection, guided"


@app.get("/health")
def health():
    return {"status": "ok", "sessions": len(SESSIONS)}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/steps")
def steps():
    return {"steps": policy.STEPS, "limits": policy.LIMITS}


@app.post("/api/sessions")
def create(body: NewSession):
    if len(SESSIONS) >= MAX_SESSIONS:
        raise HTTPException(429, "demo session limit reached")
    sid = secrets.token_hex(4)
    SESSIONS[sid] = {"procedure": body.procedure[:80], "step": 0}
    audit.append(sid, "system", "api", "session_open", {"procedure": SESSIONS[sid]["procedure"]})
    return {"session": sid, "procedure": SESSIONS[sid]["procedure"]}


@app.post("/api/sessions/{sid}/tokens/{role}")
def token(sid: str, role: str):
    if sid not in SESSIONS:
        raise HTTPException(404, "unknown session")
    if role not in auth.ROLES:
        raise HTTPException(422, "unknown role")
    device = f"{role}-{secrets.token_hex(2)}"
    return {"token": auth.issue(sid, role, device), "role": role, "device": device, "expires_in": 900}


@app.get("/api/sessions/{sid}/events")
def events(sid: str, since: int = 0):
    if sid not in SESSIONS:
        raise HTTPException(404, "unknown session")
    return {"events": audit.events(sid, since)}


@app.get("/api/sessions/{sid}/verify")
def verify(sid: str):
    if sid not in SESSIONS:
        raise HTTPException(404, "unknown session")
    return audit.verify(sid)


@app.post("/api/sessions/{sid}/demo-tamper/{seq}")
def tamper(sid: str, seq: int):
    if sid not in SESSIONS:
        raise HTTPException(404, "unknown session")
    return {"changed": audit.tamper(sid, seq)}


@app.get("/api/sessions/{sid}/replay")
def replay(sid: str):
    """Rebuilds the session state from the log alone: what a clinician or auditor sees after the fact."""
    if sid not in SESSIONS:
        raise HTTPException(404, "unknown session")
    ev = audit.events(sid)
    state = {"step": 0, "guidance": 0, "telemetry": 0, "alerts": 0, "refused": 0, "ended": False}
    for e in ev:
        if e["outcome"] != "ok":
            state["refused"] += 1
        elif e["kind"] == "step":
            state["step"] = e["payload"].get("n", state["step"])
        elif e["kind"] == "guidance":
            state["guidance"] += 1
        elif e["kind"] == "telemetry":
            state["telemetry"] += 1
            state["alerts"] += bool(policy.alerts(e["payload"]))
        elif e["kind"] == "end":
            state["ended"] = True
    return {"state": state, "events": len(ev), "chain": audit.verify(sid)}


@app.websocket("/ws/{sid}")
async def ws(ws: WebSocket, sid: str, token: str = ""):
    try:
        who = auth.verify(token, sid)
    except PermissionError as e:
        await ws.accept()
        await ws.close(code=4401, reason=str(e))
        return
    if sid not in SESSIONS:
        await ws.accept()
        await ws.close(code=4404, reason="unknown session")
        return
    await ws.accept()
    role, device = who["role"], who["device"]
    hub.join(sid, ws, role)
    await hub.broadcast(sid, {"type": "presence", "roster": hub.roster(sid)})
    try:
        while True:
            try:
                msg = await ws.receive_json()
            except ValueError:
                await ws.send_json({"type": "refused", "reason": "not valid JSON"})
                continue
            if not isinstance(msg, dict):
                await ws.send_json({"type": "refused", "reason": "message must be an object"})
                continue
            why = policy.check(role, msg)
            if why:
                ev = audit.append(sid, role, device, str(msg.get("type"))[:20], {"reason": why}, outcome="refused")
                await ws.send_json({"type": "refused", "reason": why, "seq": ev["seq"]})
                continue
            payload = {k: v for k, v in msg.items() if k != "type"}
            ev = audit.append(sid, role, device, msg["type"], payload)
            out = {"type": "event", "event": ev, "alerts": policy.alerts(payload) if msg["type"] == "telemetry" else []}
            await hub.broadcast(sid, out)
    except WebSocketDisconnect:
        pass
    finally:
        hub.leave(sid, ws)
        await hub.broadcast(sid, {"type": "presence", "roster": hub.roster(sid)})
