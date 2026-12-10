from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from mailverdict import __version__, data, engine, reader, replay

HERE = Path(__file__).parent
app = FastAPI(title="inbound-mail-verdict-replay", version=__version__)
SESSIONS: OrderedDict[str, dict] = OrderedDict()


def session(sid: str) -> dict:
    s = SESSIONS.setdefault(sid, {"safe": {}, "reported": set(), "log": []})
    SESSIONS.move_to_end(sid)
    while len(SESSIONS) > 200:
        SESSIONS.popitem(last=False)
    return s


def _message(message_id: str) -> dict:
    m = next((m for m in data.inbox() if m["id"] == message_id), None)
    if m is None:
        raise HTTPException(404, "no such message")
    return m


def _view(m: dict, fb: dict) -> dict:
    v = engine.score(m, feedback=fb)
    known = engine.baselines()[m["org"]].get(m["from_addr"])
    return m | {"verdict": v, "explanation": engine.explain(v), "org_name": data.ORGS[m["org"]]["name"], "org_age": data.ORGS[m["org"]]["age"],
                "baseline": None if known is None else {"messages": known["n"], "networks": sorted(known["networks"]), "accounts": sorted(known["accounts"])}}


class ReadIn(BaseModel):
    message_id: str
    simulate_bad: bool = False


class FeedbackIn(BaseModel):
    message_id: str
    label: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/inbox")
def inbox(x_session: str = Header("anon")) -> dict:
    fb = session(x_session[:40])
    return {"messages": [_view(m, fb) for m in data.inbox()], "log": fb["log"][-10:]}


@app.post("/api/read")
def read(body: ReadIn, request: Request, x_session: str = Header("anon")) -> dict:
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    return reader.read(_message(body.message_id), visitor, body.simulate_bad, session(x_session[:40]))


@app.post("/api/feedback")
def feedback(body: FeedbackIn, x_session: str = Header("anon")) -> dict:
    m, fb = _message(body.message_id), session(x_session[:40])
    before = engine.score(m, feedback=fb)
    if body.label == "safe":
        fb["reported"].discard(m["from_addr"])
        fb["safe"][m["from_addr"]] = {"networks": {m["network"]}, "accounts": {m["account"]} - {None}, "hours": {m["hour"]}, "links": set(m["links"])}
    elif body.label == "attack":
        fb["safe"].pop(m["from_addr"], None)
        fb["reported"].add(m["from_addr"])
    elif body.label == "reset":
        fb["safe"].clear()
        fb["reported"].clear()
    else:
        raise HTTPException(422, "label must be safe, attack or reset")
    after = engine.score(m, feedback=fb)
    if body.label == "safe" and m["from_addr"] not in engine.baselines()[m["org"]]:
        note = "Noted. This address has no history yet, so one confirmation does not make it trusted."
    else:
        note = f"Score for {m['from_addr']} went from {before['score']} to {after['score']}."
    fb["log"].append(f"{body.label}: {m['subject']} ({before['score']} -> {after['score']})")
    return {"note": note, "message": _view(m, fb)}


@app.get("/api/replay")
def replay_(version: str = "current", mode: str = "all", threshold: int = Query(engine.HOLD_AT, ge=1, le=99)) -> dict:
    if version not in engine.VERSIONS or mode not in replay.MODES:
        raise HTTPException(422, "unknown version or mode")
    return {"result": replay.run(version, mode, threshold), "compare": [replay.run(version, m, threshold) for m in replay.MODES], "ms_per_message": replay.latency_ms()}


@app.get("/api/gate")
def gate(candidate: str, threshold: int = Query(engine.HOLD_AT, ge=1, le=99)) -> dict:
    if candidate not in engine.VERSIONS or candidate == "current":
        raise HTTPException(422, "unknown candidate")
    return replay.gate(candidate, threshold)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
