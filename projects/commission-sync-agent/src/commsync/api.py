import re
import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import canary, engine, evals, llm

app = FastAPI(title="commission-sync-agent")
STATIC = Path(__file__).parent / "static"
SPACES: OrderedDict[str, engine.Workspace] = OrderedDict()
_LOCK = threading.Lock()


def space(sid: str) -> engine.Workspace:
    if not re.fullmatch(r"[A-Za-z0-9-]{1,40}", sid):
        raise HTTPException(422, "bad session id")
    with _LOCK:
        ws = SPACES.setdefault(sid, engine.Workspace())
        SPACES.move_to_end(sid)
        while len(SPACES) > 200:
            SPACES.popitem(last=False)
    return ws


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[-1].strip() or (request.client.host if request.client else "")


class EventIn(BaseModel):
    event: str
    use_model: bool = True


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(x_session: str = Header("default")):
    return {**space(x_session).snapshot(), "gateway": bool(llm.gateway_url())}


@app.post("/api/replay")
def replay(x_session: str = Header("default")):
    ws = space(x_session)
    ws.replay_samples()
    return ws.snapshot()


@app.post("/api/reset")
def reset(x_session: str = Header("default")):
    space(x_session)
    SPACES[x_session] = engine.Workspace()
    return SPACES[x_session].snapshot()


@app.post("/webhooks/transactions")
async def webhook(request: Request, x_signature: str = Header(""), x_session: str = Header("default")):
    body = await request.body()
    if len(body) > 4000:
        raise HTTPException(413, "payload too large")
    try:
        out = space(x_session).deliver(body, x_signature)
    except (ValueError, KeyError, TypeError) as e:
        raise HTTPException(422, "body must be {id, deal}") from e
    if out["status"] == "refused":
        raise HTTPException(401, out["detail"])
    return out


@app.post("/api/triage")
def triage(body: EventIn, request: Request, x_session: str = Header("default")):
    ws = space(x_session)
    if body.event not in ws.dead:
        raise HTTPException(404, "not in the dead letter queue")
    return ws.propose(body.event, body.use_model, _visitor(request))


@app.post("/api/approve")
def approve(body: EventIn, x_session: str = Header("default")):
    ws = space(x_session)
    if body.event not in ws.dead:
        raise HTTPException(404, "not in the dead letter queue")
    try:
        return ws.approve(body.event)
    except PermissionError as e:
        raise HTTPException(409, str(e)) from e


@app.post("/api/tamper")
def tamper(x_session: str = Header("default")):
    entries = space(x_session).audit.entries
    if not entries:
        raise HTTPException(409, "the log is empty")
    entries[0]["detail"] += " (edited)"
    return space(x_session).snapshot()


@app.get("/api/canary/{revision}")
def release(revision: str):
    if revision not in canary.REVISIONS:
        raise HTTPException(404, "unknown revision")
    return canary.run(revision)


@app.get("/api/eval/gate")
def eval_gate():
    return evals.gate_report()


@app.get("/api/eval/model/{event}")
def eval_model(event: str, request: Request):
    if event not in evals.EXPECTED:
        raise HTTPException(404, "unknown case")
    return evals.model_case(event, _visitor(request))
