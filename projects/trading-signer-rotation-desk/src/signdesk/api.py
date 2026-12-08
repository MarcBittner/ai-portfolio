from __future__ import annotations

import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from signdesk import evaluate, review, rotation, samples, scan, triage
from signdesk.audit import AuditLog, verify
from signdesk.signer import APPROVERS, CHAIN_ID, Refused, Signer

app = FastAPI(title="Trading signer rotation desk")
STATIC = Path(__file__).parent / "static"
MAX_DESKS = 200


class Desk:
    def __init__(self) -> None:
        self.audit = AuditLog()
        self.signer = Signer(self.audit)
        self.secret = rotation.ApiSecret(self.audit)
        self.pending: str | None = None
        self.lock = threading.Lock()


_desks: OrderedDict[str, Desk] = OrderedDict()
_desks_lock = threading.Lock()


def desk(x_session: str = Header("anon", max_length=64)) -> Desk:
    with _desks_lock:
        d = _desks.get(x_session) or Desk()
        _desks[x_session] = d
        _desks.move_to_end(x_session)
        while len(_desks) > MAX_DESKS:
            _desks.popitem(last=False)
        return d


def visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "")[:64]


class SignRequest(BaseModel):
    to: str = Field(max_length=64)
    amount_usd: int = Field(ge=0, le=10**9)
    chain_id: int = CHAIN_ID
    nonce: int | None = None
    approvals: list[str] = Field(default_factory=list, max_length=len(APPROVERS))


class Rotate(BaseModel):
    fail: bool = False


def state(d: Desk) -> dict:
    return {"keys": [{"version": k.version, "state": k.state, "fingerprint": k.fingerprint} for k in d.signer.keys[-6:]],
            "secret": d.secret.view(), "frozen": d.signer.frozen, "spent_hour": d.signer.spent_hour, "next_nonce": d.signer.next_nonce}


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def get_samples() -> dict:
    return {"changes": {k: {"title": v["title"], "description": v["description"], "path": v["path"]} for k, v in samples.changes().items()},
            "incidents": {k: {"title": v["title"], "events": v["events"]} for k, v in samples.INCIDENTS.items()}}


@app.get("/api/baseline")
def baseline() -> dict:
    files = {str(p.relative_to(samples.INFRA)): p.read_text() for p in sorted(samples.INFRA.rglob("*")) if p.is_file()}
    paths = {name: ("workflow/" + name if name.startswith("ci/") else name) for name in files}
    return {"files": files, "findings": [f for name, text in files.items() for f in scan.scan_file(paths[name], text)]}


@app.post("/api/review/{name}")
def post_review(name: str, who: str = Depends(visitor)) -> dict:
    change = samples.changes().get(name)
    if not change:
        raise HTTPException(404, "unknown sample")
    return review.review(change, who)


@app.get("/api/state")
def get_state(d: Desk = Depends(desk)) -> dict:
    return state(d)


@app.post("/api/sign")
def post_sign(body: SignRequest, d: Desk = Depends(desk)) -> dict:
    with d.lock:
        req = body.model_dump(exclude={"approvals"})
        if req["nonce"] is None:
            req["nonce"] = d.signer.next_nonce
        try:
            result = {"signed": True, **d.signer.sign(req, body.approvals)}
        except Refused as e:
            result = {"signed": False, "code": e.code, "reason": e.reason}
        return {"request": req, **result, "state": state(d)}


@app.post("/api/rotate/key")
def post_rotate_key(body: Rotate, d: Desk = Depends(desk)) -> dict:
    with d.lock:
        try:
            steps = rotation.rotate_key(d.signer, body.fail)
        except Refused as e:
            raise HTTPException(409, e.reason) from e
        return {"steps": steps, "state": state(d)}


@app.post("/api/rotate/retire")
def post_retire(d: Desk = Depends(desk)) -> dict:
    with d.lock:
        return {"retired": rotation.retire_old(d.signer), "state": state(d)}


@app.post("/api/rotate/secret")
def post_rotate_secret(body: Rotate, d: Desk = Depends(desk)) -> dict:
    with d.lock:
        return {"steps": d.secret.rotate(body.fail), "state": state(d)}


@app.post("/api/incident/{name}")
def post_incident(name: str, d: Desk = Depends(desk), who: str = Depends(visitor)) -> dict:
    incident = samples.INCIDENTS.get(name)
    if not incident:
        raise HTTPException(404, "unknown incident")
    result = triage.triage(incident["events"], who)
    with d.lock:
        d.pending = result["action"]
        d.audit.add("triage", incident=name, proposed=result["action"], model=result["model"]["tier"])
    return result


@app.post("/api/approve")
def approve(d: Desk = Depends(desk)) -> dict:
    with d.lock:
        action, d.pending = d.pending, None
        if action is None:
            raise HTTPException(409, "nothing waiting for approval")
        if action == "freeze_signing":
            d.signer.frozen = True
            done = "signing frozen; try the signer above"
        elif action == "revoke_key":
            r = rotation.revoke_current(d.signer)
            done = (f"key v{r['revoked']} revoked with no overlap, v{r['replacement']} current; "
                    f"old signatures accepted: {r['old_signature_accepted']}")
        elif action == "rotate_key":
            rotation.rotate_key(d.signer)
            d.secret.rotate()
            done = "signing key and API secret rotated with overlap"
        else:
            done = "closed with no change"
        d.audit.add("approved", action=action)
        return {"action": action, "done": done, "state": state(d)}


@app.post("/api/reset")
def reset(x_session: str = Header("anon", max_length=64)) -> dict:
    with _desks_lock:
        _desks.pop(x_session, None)
    return {"ok": True}


@app.get("/api/audit")
def get_audit(tamper: bool = False, d: Desk = Depends(desk)) -> dict:
    entries = [dict(e) for e in d.audit.entries]
    if tamper and entries:
        entries[0] = {**entries[0], "detail": {**entries[0]["detail"], "edited": True}}
    return {"entries": entries[-12:], "total": len(entries), "broken_at": verify(entries)}


@app.get("/api/eval")
def get_eval() -> dict:
    return evaluate.report()
