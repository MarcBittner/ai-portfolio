import re
from collections import OrderedDict
from dataclasses import asdict
from pathlib import Path
from threading import Lock, Thread

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import evalset, hashing, note
from .pipeline import AuditLog, Refused, Workspace

STATIC = Path(__file__).parent / "static"
KNOWN = hashing.KnownList()
MAX_WORKSPACES = 100

app = FastAPI(title="Upload match review queue")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
_spaces: OrderedDict[str, Workspace] = OrderedDict()
_lock = Lock()
# The eval takes several seconds on a small box, so it is computed before anyone asks.
Thread(target=evalset.run, args=(KNOWN,), daemon=True).start()


def space(session: str) -> Workspace:
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", session):
        raise HTTPException(400, "bad session id")
    ws = _spaces.get(session)
    if ws is None:
        ws = _spaces[session] = Workspace(KNOWN)
        while len(_spaces) > MAX_WORKSPACES:
            _spaces.popitem(last=False)
    _spaces.move_to_end(session)
    return ws


class Upload(BaseModel):
    key: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9._-]+$")
    partner: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9._-]+$")
    seed: int = Field(ge=0, le=100000)
    transform: str = "original"


class Claim(BaseModel):
    reviewer: str = Field(min_length=1, max_length=40)


class Decision(Claim):
    verdict: str
    reason: str = Field(max_length=300)


def act(session: str, fn) -> dict:
    with _lock:
        ws = space(session)
        try:
            fn(ws)
        except Refused as e:
            raise HTTPException(409, str(e)) from e
        return ws.snapshot()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True, "listed": len(KNOWN.items)}


@app.get("/api/state")
def state(x_session: str = Header()):
    return act(x_session, lambda ws: None)


@app.post("/api/reset")
def reset(x_session: str = Header()):
    with _lock:
        _spaces.pop(x_session, None)
    return act(x_session, lambda ws: None)


@app.post("/api/sample")
def sample(x_session: str = Header()):
    return act(x_session, lambda ws: ws.run_sample())


@app.post("/api/uploads")
def upload(body: Upload, x_session: str = Header()):
    def go(ws: Workspace):
        ws.submit(body.key, body.partner, body.seed, body.transform)
        ws.drain()

    return act(x_session, go)


@app.post("/api/jobs/{job_id}/replay")
def replay(job_id: str, x_session: str = Header()):
    return act(x_session, lambda ws: ws.replay(job_id))


@app.post("/api/jobs/{job_id}/claim")
def claim(job_id: str, body: Claim, x_session: str = Header()):
    return act(x_session, lambda ws: ws.claim(job_id, body.reviewer))


@app.post("/api/jobs/{job_id}/decide")
def decide(job_id: str, body: Decision, x_session: str = Header()):
    return act(x_session, lambda ws: ws.decide(job_id, body.reviewer, body.verdict, body.reason))


@app.post("/api/jobs/{job_id}/note")
def briefing(job_id: str, request: Request, x_session: str = Header()):
    with _lock:
        job = space(x_session).jobs.get(job_id)
    if job is None or job.result is None or job.result["kind"] == "none":
        raise HTTPException(404, "no match to brief")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    job.note = note.brief(job, visitor)
    return job.note


@app.get("/api/jobs/{job_id}/pixels")
def pixels(job_id: str, session: str):
    with _lock:
        ws = space(session)
        job = ws.jobs.get(job_id)
        if job is None:
            raise HTTPException(404, "no such job")
        listed = None
        if job.result and job.result["known"]:
            listed = hashing.pattern(KNOWN.items[job.result["known"]].seed)
        return {"upload": ws.image(job), "listed": listed, "job": asdict(job)}


@app.get("/api/audit/verify")
def verify(x_session: str = Header(), tamper: bool = False):
    with _lock:
        entries = [dict(e) for e in space(x_session).audit.entries]
    edited = None
    if tamper and entries:
        edited = (len(entries) + 1) // 2
        entries[edited - 1]["detail"] = "(quietly rewritten)"
    return AuditLog.verify(entries) | {"edited": edited}


@app.get("/api/eval")
def eval_report():
    return evalset.run(KNOWN)
