"""FastAPI service. State is one in-memory workspace per visitor (header
x-workspace); nothing a visitor does touches anyone else's."""

from __future__ import annotations

import re
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from board_gov import __version__, auth, data, evaluate, llm, minutes, sheet
from board_gov.store import Denied, Store

STATIC = Path(__file__).parent / "static"
MAX_WORKSPACES = 40
WORKSPACE_TTL = 3600

app = FastAPI(title="board-governance-rls-demo", version=__version__)
_worlds: OrderedDict[str, Store] = OrderedDict()
_cache: dict = {}
STATUS = {"not_found": 404, "forbidden": 403, "conflict": 409, "bad_request": 400}


def _world(ws: str | None) -> Store:
    import time
    now = time.time()
    for k in [k for k, v in _worlds.items() if now - v.created > WORKSPACE_TTL]:
        del _worlds[k]
    if not ws or not re.fullmatch(r"[A-Za-z0-9_-]{8,40}", ws):
        ws = uuid.uuid4().hex[:16]
    if ws not in _worlds:
        _worlds[ws] = Store()
        while len(_worlds) > MAX_WORKSPACES:
            _worlds.popitem(last=False)
    _worlds[ws].ws = ws
    return _worlds[ws]


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _repo(store: Store, authorization: str | None):
    token = (authorization or "").removeprefix("Bearer ").strip()
    user_id = store.sessions.resolve(token)
    p = store.principal(user_id) if user_id else None
    if p is None:
        raise HTTPException(401, "sign in with a password and an MFA code first")
    return store.repo(p), p


def _do(fn):
    try:
        return fn()
    except Denied as exc:
        raise HTTPException(STATUS[exc.kind], exc.why) from exc


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "gateway": llm.configured(),
            "workspaces": len(_worlds)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/people")
def people(x_workspace: str | None = Header(None)) -> dict:
    s = _world(x_workspace)
    orgs = {r["id"]: r["name"] for r in s.db.execute("SELECT id, name FROM orgs")}
    mids = {r["org_id"]: r["id"] for r in s.db.execute("SELECT id, org_id FROM meetings")}
    return {"workspace": s.ws, "password": data.DEMO_PASSWORD, "probe_ids": mids,
            "people": [{"name": r["name"], "email": r["email"], "role": r["role"],
                        "org": orgs[r["org_id"]], "org_id": r["org_id"]}
                       for r in s.db.execute("SELECT * FROM users ORDER BY rowid")]}


class Login(BaseModel):
    email: str
    password: str


class Mfa(BaseModel):
    pending: str
    code: str


@app.post("/api/login")
def login(body: Login, x_workspace: str | None = Header(None)) -> dict:
    s = _world(x_workspace)
    email = body.email.strip().lower()
    if s.sessions.locked(email):
        raise HTTPException(429, "too many failed attempts, wait a minute")
    u = s.user_by_email(email)
    ok = u is not None and auth.hash_password(body.password, u["salt"]) == u["pw_hash"]
    if not ok:
        s.sessions.fail(email)
        if u is not None:
            s.audit_append(u["org_id"], u["id"], u["name"], "login.password_failed", u["id"])
        raise HTTPException(401, "wrong email or password")
    return {"pending": s.sessions.start(u["id"]), "mfa_required": True}


@app.get("/api/demo-authenticator")
def demo_authenticator(pending: str, x_workspace: str | None = Header(None)) -> dict:
    s = _world(x_workspace)
    uid = s.sessions.pending_user(pending)
    if uid is None:
        raise HTTPException(401, "login expired")
    email = s.db.execute("SELECT email FROM users WHERE id=?", (uid,)).fetchone()["email"]
    return {"code": auth.totp(auth.totp_secret_for(email)),
            "note": "stand-in for an authenticator app, offered only for these synthetic users"}


@app.post("/api/mfa")
def mfa(body: Mfa, x_workspace: str | None = Header(None)) -> dict:
    s = _world(x_workspace)
    uid = s.sessions.pending_user(body.pending)
    if uid is None:
        raise HTTPException(401, "login expired, start again")
    u = s.db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if s.sessions.locked(u["email"]):
        raise HTTPException(429, "too many failed attempts, wait a minute")
    if not auth.verify_totp(auth.totp_secret_for(u["email"]), body.code):
        s.sessions.fail(u["email"])
        s.audit_append(u["org_id"], u["id"], u["name"], "login.mfa_failed", u["id"])
        raise HTTPException(401, "that code is not valid")
    token = s.sessions.finish(body.pending)
    s.audit_append(u["org_id"], u["id"], u["name"], "login.ok", u["id"], detail="password + MFA")
    return {"token": token}


@app.get("/api/me")
def me(x_workspace: str | None = Header(None), authorization: str | None = Header(None)):
    repo, _ = _repo(_world(x_workspace), authorization)
    return repo.me()


@app.get("/api/meetings")
def meetings(x_workspace: str | None = Header(None), authorization: str | None = Header(None)):
    repo, _ = _repo(_world(x_workspace), authorization)
    return _do(repo.list_meetings)


@app.get("/api/meetings/{meeting_id}")
def meeting(meeting_id: str, x_workspace: str | None = Header(None),
            authorization: str | None = Header(None)):
    repo, _ = _repo(_world(x_workspace), authorization)
    return _do(lambda: repo.get_meeting(meeting_id))


class NewMeeting(BaseModel):
    title: str
    date: str
    transcript: str


@app.post("/api/meetings")
def create_meeting(body: NewMeeting, x_workspace: str | None = Header(None),
                   authorization: str | None = Header(None)):
    repo, _ = _repo(_world(x_workspace), authorization)
    lines = []
    for raw in body.transcript.splitlines():
        if ":" in raw:
            speaker, text = raw.split(":", 1)
            if speaker.strip() and text.strip():
                lines.append((speaker.strip()[:60], text.strip()[:500]))
    if not (1 <= len(lines) <= 60):
        raise HTTPException(400, "transcript needs 1 to 60 lines like 'Name: text'")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", body.date):
        raise HTTPException(400, "date must be YYYY-MM-DD")
    try:
        minutes.date.fromisoformat(body.date)
    except ValueError as exc:
        raise HTTPException(400, "date must be a real date") from exc
    return {"id": _do(lambda: repo.create_meeting(body.title.strip()[:120] or "Untitled",
                                                  body.date, lines))}


@app.post("/api/meetings/{meeting_id}/minutes")
def generate(meeting_id: str, request: Request, x_workspace: str | None = Header(None),
             authorization: str | None = Header(None)):
    repo, _ = _repo(_world(x_workspace), authorization)
    m = _do(lambda: repo.get_meeting(meeting_id))
    if not m["can_write"]:
        raise HTTPException(403, "your role cannot generate minutes here")
    result = minutes.analyse(m["lines"], repo.members(), m["date"], visitor=_visitor(request))
    _do(lambda: repo.save_analysis(meeting_id, result))
    return _do(lambda: repo.get_meeting(meeting_id))


class Decision(BaseModel):
    decision: str


@app.post("/api/items/{item_id}/decision")
def decide(item_id: str, body: Decision, x_workspace: str | None = Header(None),
           authorization: str | None = Header(None)):
    repo, _ = _repo(_world(x_workspace), authorization)
    return _do(lambda: repo.decide_item(item_id, body.decision))


@app.post("/api/items/{item_id}/done")
def done(item_id: str, x_workspace: str | None = Header(None),
         authorization: str | None = Header(None)):
    repo, _ = _repo(_world(x_workspace), authorization)
    return _do(lambda: repo.mark_done(item_id))


class Share(BaseModel):
    shared: bool


@app.post("/api/meetings/{meeting_id}/share")
def share(meeting_id: str, body: Share, x_workspace: str | None = Header(None),
          authorization: str | None = Header(None)):
    repo, _ = _repo(_world(x_workspace), authorization)
    _do(lambda: repo.set_shared(meeting_id, body.shared))
    return {"shared": body.shared}


@app.get("/api/audit")
def audit(x_workspace: str | None = Header(None), authorization: str | None = Header(None)):
    repo, _ = _repo(_world(x_workspace), authorization)
    return _do(repo.audit_log)


@app.get("/api/security-sheet")
def security_sheet() -> dict:
    if "sheet" not in _cache:
        _cache["sheet"] = sheet.run()
    return _cache["sheet"]


@app.get("/api/eval")
def eval_report() -> dict:
    if "eval" not in _cache:
        _cache["eval"] = evaluate.run()
    return {**_cache["eval"], "gate_thresholds": evaluate.GATE}
