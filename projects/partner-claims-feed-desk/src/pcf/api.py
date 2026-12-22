from __future__ import annotations

import json
import re
import secrets
from collections import OrderedDict
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse

from . import records, samples
from .pipeline import Pipeline

HERE = Path(__file__).parent
# Public by design: the page signs its own sample events with it. A real partner secret would live in Secrets Manager.
DEMO_SECRET = "demo-partner-secret"
MAX_SESSIONS = 200
MAX_MESSAGES = 200

app = FastAPI(title="Partner claims feed desk")
sessions: OrderedDict[str, Pipeline] = OrderedDict()
lock = Lock()


def pipeline(session: str) -> Pipeline:
    if not re.fullmatch(r"[a-z0-9-]{8,40}", session):
        raise HTTPException(400, "bad session id")
    p = sessions.get(session) or Pipeline()
    sessions[session] = p
    sessions.move_to_end(session)
    while len(sessions) > MAX_SESSIONS:
        sessions.popitem(last=False)
    if p.queue.depth() > MAX_MESSAGES or len(p.store.rows("select n from audit")) > 2000:
        sessions[session] = p = Pipeline()
    return p


def state(p: Pipeline) -> dict:
    return {
        "queue_depth": p.queue.depth(),
        "dead_letters": p.queue.dead_letters(),
        "panel": p.store.panel(),
        "claims": p.store.rows("select claim_id, version, member_id, setting, paid_cents, cancelled, source from claim_line order by claim_id, line"),
        "log": p.store.rows("select n, kind, detail from audit order by n desc limit 40"),
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/design", response_class=PlainTextResponse)
def design():
    return (HERE / "static" / "DESIGN.md").read_text()


@app.get("/api/samples")
def list_samples():
    return {
        "session": secrets.token_hex(8),
        "files": {k: {"name": n, "label": label, "text": text} for k, (n, label, text) in samples.FILES.items()},
        "events": {k: {"id": i, "label": label, "record": rec} for k, (i, label, rec) in samples.EVENTS.items()},
    }


@app.get("/api/state")
def get_state(x_session: str = Header()):
    with lock:
        return state(pipeline(x_session))


@app.post("/api/files/{key}")
def load_file(key: str, x_session: str = Header()):
    if key not in samples.FILES:
        raise HTTPException(404, "no such sample")
    name, _, text = samples.FILES[key]
    with lock:
        p = pipeline(x_session)
        return {"result": p.load_file(name, text), **state(p)}


@app.post("/api/events/{key}/send")
def send_sample_event(key: str, tamper: bool = False, x_session: str = Header()):
    if key not in samples.EVENTS:
        raise HTTPException(404, "no such sample")
    event_id, _, record = samples.EVENTS[key]
    body = json.dumps({"id": event_id, "record": record}).encode()
    signature = records.sign(DEMO_SECRET, body)
    if tamper:
        body = body.replace(b'"paid": ', b'"paid": 9')
    with lock:
        p = pipeline(x_session)
        return {"result": receive_event(p, body, signature), **state(p)}


def receive_event(p: Pipeline, body: bytes, signature: str) -> dict:
    if not records.verify(DEMO_SECRET, body, signature):
        p.store.log("event rejected", "signature does not match the body")
        return {"status": "rejected", "queued": 0, "reason": "bad signature"}
    try:
        event = json.loads(body)
        return p.accept_event(str(event["id"]), dict(event["record"]))
    except (ValueError, KeyError, TypeError) as e:
        raise HTTPException(422, "event must be {id, record}") from e


@app.post("/webhooks/claims", status_code=202)
async def webhook(request: Request, x_signature: str = Header(), x_session: str = Header()):
    body = await request.body()
    if len(body) > 4096:
        raise HTTPException(413, "event too large")
    with lock:
        result = receive_event(pipeline(x_session), body, x_signature)
    if result["status"] == "rejected":
        raise HTTPException(401, result["reason"])
    return result


@app.post("/api/worker")
def run_worker(crash: bool = False, x_session: str = Header()):
    with lock:
        p = pipeline(x_session)
        p.crash_before_ack = int(crash)
        return {"result": {"processed": p.drain()}, **state(p)}


@app.post("/api/redrive")
def redrive(x_session: str = Header()):
    with lock:
        p = pipeline(x_session)
        moved = p.queue.redrive()
        p.store.log("redrive", f"{moved} dead letters back on the queue")
        return {"result": {"redriven": moved}, **state(p)}
