import json
import re
import secrets
import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import assess, corpus, evals, gateway, index, parse
from .pipeline import Worker
from .queue import Queue
from .tracing import Tracer

WEB = Path(__file__).parent / "web"
MAX_UPLOAD = 1_000_000
MAX_SESSIONS = 40

app = FastAPI(title="Vendor evidence pipeline", version="0.1.0")


class Session:
    def __init__(self):
        self.lock = threading.Lock()
        self.files = corpus.load()
        self.tracer = Tracer()
        self.index = index.Index()
        self.queue = Queue()
        self.worker = Worker(self.index, self.files, self.tracer)
        self.gateway = gateway.Gateway()
        self.findings: list[dict] = []


_sessions: OrderedDict[str, Session] = OrderedDict()
_guard = threading.Lock()


def session(sid: str) -> Session:
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", sid):
        raise HTTPException(422, "bad session id")
    with _guard:
        if sid not in _sessions:
            _sessions[sid] = Session()
            while len(_sessions) > MAX_SESSIONS:
                _sessions.popitem(last=False)
        _sessions.move_to_end(sid)
        return _sessions[sid]


def state(s: Session) -> dict:
    return {
        "vendor": corpus.VENDOR,
        "files": [{"name": n, "bytes": len(d)} for n, d in s.files.items()],
        "log": s.worker.log,
        "queued": len(s.queue.ready),
        "dead": [{"file": m.body["file"], "error": m.error, "attempts": m.receive_count} for m in s.queue.dead],
        "chunks": len(s.index.rows),
        "findings": s.findings,
        "spend": s.gateway.spend,
        "calls": s.gateway.calls,
        "cache_hits": s.gateway.hits,
        "trace": s.tracer.rows(),
        "real_model": bool(gateway.real_model_url()),
    }


class Ingest(BaseModel):
    deliver_twice: bool = False


class Assess(BaseModel):
    throttled: list[str] = Field(default_factory=list, max_length=3)
    budget: float = Field(default=0.02, ge=0, le=1)


@app.get("/health")
def health():
    return {"status": "ok", "ocr": parse.ocr_available()}


@app.get("/api/state")
def get_state(x_session: str = Header()):
    s = session(x_session)
    with s.lock:
        return state(s)


@app.post("/api/reset")
def reset(x_session: str = Header()):
    with _guard:
        _sessions.pop(x_session, None)
    return state(session(x_session))


@app.post("/api/ingest")
def ingest(body: Ingest, x_session: str = Header()):
    s = session(x_session)
    with s.lock:
        for name in s.files:
            s.queue.send({"file": name})
        if body.deliver_twice:
            s.queue.send({"file": next(iter(s.files))})
        s.worker.log.clear()
        s.queue.dead.clear()
        s.findings = []
        s.queue.drain(s.worker.handler)
        return state(s)


@app.post("/api/redrive")
def redrive(x_session: str = Header()):
    s = session(x_session)
    with s.lock:
        if not s.queue.dead:
            raise HTTPException(409, "the dead-letter queue is empty")
        for m in s.queue.dead:
            if m.body["file"] == corpus.BROKEN:
                s.files[corpus.BROKEN] = corpus.corrected()
        s.queue.redrive()
        s.findings = []
        s.queue.drain(s.worker.handler)
        return state(s)


@app.put("/api/files/{name}")
async def upload(name: str, request: Request, x_session: str = Header()):
    if not re.fullmatch(r"[\w][\w .-]{0,60}\.(pdf|xlsx|html|htm|txt)", name, re.IGNORECASE):
        raise HTTPException(422, "use a .pdf, .xlsx, .html or .txt file name")
    data = b""
    async for part in request.stream():
        data += part
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "file is over 1 MB")
    if not data:
        raise HTTPException(422, "empty file")
    s = session(x_session)
    with s.lock:
        if name not in s.files and len(s.files) >= len(corpus.FILES) + 3:
            raise HTTPException(409, "three uploads is the limit; reset to start again")
        s.files[name] = data
        return state(s)


@app.post("/api/assess")
def run_assess(body: Assess, x_session: str = Header()):
    s = session(x_session)
    with s.lock:
        if not s.index.rows:
            raise HTTPException(409, "nothing is indexed yet: run the pipeline first")
        s.findings = assess.assess(s, body.throttled, body.budget)
        return state(s)


@app.post("/api/findings/{qid}/real-model")
def real_model(qid: str, x_session: str = Header()):
    q = next((q for q in assess.QUESTIONS if q["id"] == qid), None)
    if not q:
        raise HTTPException(404, "no such question")
    if not gateway.real_model_url():
        raise HTTPException(409, "no model endpoint is configured")
    s = session(x_session)
    with s.lock:
        chunks = s.index.search(q["ask"], k=3)
    if not chunks:
        raise HTTPException(409, "run the pipeline first")
    system = ("You review vendor security evidence. Reply with only JSON: "
              '{"status": "met" | "gap" | "no_evidence", "quote": "<words copied exactly from the evidence>"}')
    try:
        text = gateway.real_model(system, assess.prompt(q, chunks), x_session[:32])
    except Exception as e:  # litellm raises many types; the visitor needs one plain message
        raise HTTPException(424, f"the model did not answer ({type(e).__name__}); the finding above is unchanged") from e
    try:
        finding, c = assess.validate(text, chunks)
    except ValueError as e:
        return {"accepted": False, "reason": str(e), "raw": text[:400]}
    return {"accepted": True, "status": finding.status, "quote": finding.quote,
            "source": f"{c['doc']}, {c['where']}" if c else "", "raw": json.dumps(finding.model_dump())}


@app.get("/api/eval/{name}")
def run_eval(name: str):
    if name not in evals.CANDIDATES:
        raise HTTPException(404, "no such candidate")
    return evals.gate(name)


@app.get("/api/session")
def new_session():
    return {"id": secrets.token_hex(16)}


@app.get("/")
def home():
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
