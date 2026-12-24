import json
import secrets
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import connectors, draft, evals
from .checks import screen_brief
from .data import CHANNELS, ROLES, SAMPLE_BRIEFS
from .store import Refused, Workspace

app = FastAPI(title="Promotional claim release pipeline")
STATIC = Path(__file__).parent / "static"
SECRET = secrets.token_bytes(32)
MAX_VISITORS = 200
MODEL_CAP = 8
visitors: OrderedDict[str, Workspace] = OrderedDict()
visitors_lock = threading.Lock()


def workspace(request: Request, response: Response) -> Workspace:
    sid = request.cookies.get("sid", "")
    with visitors_lock:
        if sid not in visitors:
            sid = secrets.token_urlsafe(18)
            visitors[sid] = Workspace()
            while len(visitors) > MAX_VISITORS:
                visitors.popitem(last=False)
            response.set_cookie("sid", sid, httponly=True, samesite="lax", max_age=21600)
        visitors.move_to_end(sid)
        return visitors[sid]


Visitor = Annotated[Workspace, Depends(workspace)]


@app.middleware("http")
async def private(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.exception_handler(Refused)
async def refused(_: Request, exc: Refused):
    return JSONResponse({"error": str(exc)}, status_code=exc.status)


class Brief(BaseModel):
    brief: str = Field(min_length=8, max_length=600)
    channel: str
    use_model: bool = True


class Line(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    claim_id: str | None = None


class Edit(BaseModel):
    subject: str = Field(min_length=1, max_length=120)
    lines: list[Line] = Field(min_length=1, max_length=8)


class Signature(BaseModel):
    role: str
    version: int = 0
    reason: str = Field(default="", max_length=200)


class Release(BaseModel):
    lose_reply: bool = False


class Withdraw(BaseModel):
    claim_id: str
    event_id: str = Field(default="", max_length=40)
    bad_signature: bool = False


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(ws: Visitor):
    with ws.lock:
        return {"claims": list(ws.claims.values()), "channels": CHANNELS, "roles": ROLES, "samples": SAMPLE_BRIEFS,
                "pieces": [ws.view(p) for p in reversed(ws.pieces.values())],
                "targets": connectors.TARGETS, "mapping": connectors.MAPPING,
                "records": {t: list(r.values()) for t, r in ws.records.items()},
                "log": ws.log[-60:][::-1], "log_intact": ws.log_intact()}


@app.post("/api/pieces")
def create(body: Brief, request: Request, ws: Visitor):
    if body.channel not in CHANNELS:
        raise Refused("Unknown channel.", 422)
    clean, notes = screen_brief(body.brief)
    with ws.lock:
        use_model = body.use_model and ws.model_calls < MODEL_CAP
        ws.model_calls += use_model
        claims = {k: dict(v) for k, v in ws.claims.items()}
    visitor = request.headers.get("cf-connecting-ip") or request.cookies.get("sid", "")
    made = draft.draft(clean, body.channel, claims, visitor, use_model)
    if body.use_model and not use_model:
        made["note"] = f"This session has used its {MODEL_CAP} model drafts. The rule-built writer made this one."
    with ws.lock:
        piece = ws.add(made | {"channel": body.channel, "title": clean[:70], "brief": clean, "brief_notes": notes})
        return ws.view(piece)


@app.put("/api/pieces/{piece_id}")
def edit(piece_id: str, body: Edit, ws: Visitor):
    with ws.lock:
        return ws.view(ws.edit(piece_id, body.subject, [x.model_dump() for x in body.lines]))


@app.post("/api/pieces/{piece_id}/sign")
def sign(piece_id: str, body: Signature, ws: Visitor):
    with ws.lock:
        return ws.view(ws.sign(piece_id, body.role, body.version))


@app.post("/api/pieces/{piece_id}/reject")
def reject(piece_id: str, body: Signature, ws: Visitor):
    with ws.lock:
        return ws.view(ws.reject(piece_id, body.role, body.reason))


@app.post("/api/pieces/{piece_id}/release")
def release(piece_id: str, body: Release, ws: Visitor):
    with ws.lock:
        return ws.view(ws.release(piece_id, body.lose_reply))


def receive(ws: Workspace, raw: bytes, signature: str) -> dict:
    if not connectors.verify(SECRET, raw, signature):
        with ws.lock:
            ws.record("webhook", "rejected", "signature did not match; nothing changed")
        raise Refused("Signature did not match. Nothing changed.", 401)
    with ws.lock:
        return ws.withdraw(json.loads(raw))


@app.post("/hooks/vault")
async def hook(request: Request, ws: Visitor):
    return receive(ws, await request.body(), request.headers.get("x-signature", ""))


@app.post("/api/simulate/withdraw")
def simulate(body: Withdraw, ws: Visitor):
    """Plays the vault's part: builds the event, signs it and hands it to the same receiver the webhook route uses."""
    raw = connectors.event_body(body.event_id or f"evt-{secrets.token_hex(4)}", body.claim_id)
    signature = connectors.sign(b"not-the-secret" if body.bad_signature else SECRET, raw)
    return receive(ws, raw, signature) | {"event_id": json.loads(raw)["event_id"]}


@app.get("/api/evals")
def run_evals():
    return evals.run()


@app.post("/api/reset")
def reset(request: Request):
    with visitors_lock:
        visitors.pop(request.cookies.get("sid", ""), None)
    return {"ok": True}
