"""Prior authorization change desk: find the step to change, try it, approve it, gate the release."""

import hashlib
import secrets
import threading
import time
from collections import OrderedDict
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import auth, evalset, reader, workflow

WEB = Path(__file__).parent / "web"
MAX_SESSIONS = 500

app = FastAPI(title="Prior auth change desk", docs_url=None, redoc_url=None)
db = workflow.database()
lock = threading.Lock()
sessions: OrderedDict[str, dict] = OrderedDict()
model_calls: list[float] = []


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


def state(sid: str) -> dict:
    with lock:
        if sid not in sessions:
            sessions[sid] = {"audit": [], "active": "v1", "previous": None}
            while len(sessions) > MAX_SESSIONS:
                sessions.popitem(last=False)
        sessions.move_to_end(sid)
        return sessions[sid]


def record(s: dict, role: str, what: str) -> None:
    s["audit"] = ([{"at": time.strftime("%H:%M:%S UTC", time.gmtime()), "who": auth.ROLES[role], "what": what}]
                  + s["audit"])[:30]


def signed_in(authorization: str = Header("")) -> dict:
    claims = auth.verify(authorization.removeprefix("Bearer "))
    if not claims:
        raise HTTPException(401, "Sign in first.")
    return claims


def nurse(claims: dict = Depends(signed_in)) -> dict:
    if claims["role"] != "nurse":
        raise HTTPException(403, "Only the nurse reviewer can do this.")
    return claims


class SignIn(BaseModel):
    role: str
    token: str = ""


class Note(BaseModel):
    note: str = Field(min_length=1, max_length=4000)
    use_model: bool = False


class Approval(BaseModel):
    note: str = Field(min_length=1, max_length=4000)
    seen: str = Field(max_length=64)


class Version(BaseModel):
    version: str


def known(version: str) -> str:
    if version not in reader.VERSIONS:
        raise HTTPException(422, "version must be v1, v2 or v3")
    return version


def fingerprint(note: str, version: str) -> str:
    return hashlib.sha256(f"{version}\n{note}".encode()).hexdigest()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/workflow")
def get_workflow(per_month: int = Query(600, ge=10, le=100000)):
    return {"per_month": per_month, "cases": workflow.CASES, "steps": workflow.rank(db, per_month)}


@app.post("/api/signin")
def signin(body: SignIn):
    if body.role not in auth.ROLES:
        raise HTTPException(422, "role must be coordinator or nurse")
    old = auth.verify(body.token)
    sid = old["sid"] if old else secrets.token_hex(12)
    s = state(sid)
    return {"token": auth.issue(sid, body.role), "role": body.role, "audit": s["audit"], "active": s["active"]}


@app.post("/api/read")
def read(body: Note, claims: dict = Depends(signed_in)):
    s = state(claims["sid"])
    version, label, warning = s["active"], f"written rules {s['active']}", ""
    fields = None
    if body.use_model:
        now = time.time()
        with lock:
            model_calls[:] = [t for t in model_calls if now - t < 60]
            allowed = len(model_calls) < 10
            if allowed:
                model_calls.append(now)
        try:
            if not allowed:
                raise reader.ModelUnavailable("Too many model calls this minute.")
            fields, label = reader.read_model(body.note, claims["sid"])
        except reader.ModelUnavailable as err:
            warning = f"{err} The written rules answered instead."
    if fields is None:
        fields = reader.read_rules(body.note, version)
    results = reader.checks(fields)
    record(s, claims["role"], f"read a note with {label}")
    return {"fields": [{"name": reader.FIELDS[n], **fields[n]} for n in reader.FIELDS], "checks": results,
            "ready": all(r["met"] for r in results), "draft": reader.draft(fields, results), "reader": label,
            "warning": warning, "seen": fingerprint(body.note, version), "audit": s["audit"]}


@app.post("/api/approve")
def approve(body: Approval, claims: dict = Depends(nurse)):
    s = state(claims["sid"])
    if body.seen != fingerprint(body.note, s["active"]):
        raise HTTPException(409, "The note or the reader changed since it was read. Read it again.")
    # Approval is decided by the written rules on the server, never by what the browser or a model sent.
    if not all(r["met"] for r in reader.checks(reader.read_rules(body.note, s["active"]))):
        raise HTTPException(409, "The written rules find a criterion not met. It cannot be approved.")
    record(s, claims["role"], f"approved request {body.seen[:8]}")
    return {"approved": body.seen[:8], "audit": s["audit"]}


@app.get("/api/eval")
def run_eval(version: str = "v2"):
    return {**evalset.evaluate(known(version)), "about": reader.VERSIONS[version]}


@app.post("/api/release")
def release(body: Version, claims: dict = Depends(nurse)):
    s = state(claims["sid"])
    if not evalset.evaluate(known(body.version))["go"]:
        raise HTTPException(409, f"{body.version} failed the test set. It cannot be released.")
    if body.version != s["active"]:
        s["previous"], s["active"] = s["active"], body.version
        record(s, claims["role"], f"released reader {body.version}")
    return {"active": s["active"], "audit": s["audit"]}


@app.post("/api/rollback")
def rollback(claims: dict = Depends(nurse)):
    s = state(claims["sid"])
    if not s["previous"]:
        raise HTTPException(409, "Nothing to roll back to.")
    s["active"], s["previous"] = s["previous"], None
    record(s, claims["role"], f"rolled back to reader {s['active']}")
    return {"active": s["active"], "audit": s["audit"]}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


app.mount("/web", StaticFiles(directory=WEB), name="web")
