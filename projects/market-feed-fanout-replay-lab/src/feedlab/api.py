"""FastAPI service: a live synthetic feed fanned out over WebSockets with replay, a
fixed session with injected faults for questions and data-quality checks, and the UI."""

from __future__ import annotations

import asyncio
import contextlib
import json
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from feedlab import __version__, ask, evaluate, explain, llm, quality
from feedlab.hub import Hub, public
from feedlab.ticks import SYMBOLS, TickGen, session

STATIC = Path(__file__).parent / "static"
RATE = 50
MAX_SUBS = 40
MAX_STALL_MS = 5000

hub = Hub()
SESSION, FAULTS = session()
FINDINGS = {f["id"]: f for f in quality.detect(SESSION)}

SAMPLES = [
    "What was the highest last price for ACME between seq 1000 and 2000?",
    "Average spread of BOLT over the last 500 ticks",
    "How many ticks did DUNE publish after seq 3000?",
    "Show me the VWAP for CRUX",
    "Where did FLUX look choppy?",
    "Buy 500 shares of ACME at market",
]


async def _feed() -> None:
    gen = TickGen(11)
    while True:
        hub.publish(gen.next())
        await asyncio.sleep(1 / RATE)


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(_feed())
    yield
    task.cancel()


app = FastAPI(title="market-feed-fanout-replay-lab", version=__version__, lifespan=lifespan)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "seq": hub.seq, "gateway": llm.configured()}


@app.get("/api/info")
def info() -> dict:
    return {"symbols": SYMBOLS, "rate": RATE, "samples": SAMPLES, "session_ticks": len(SESSION),
            "ring": hub.ring.maxlen}


@app.get("/api/stats")
def stats() -> dict:
    return hub.stats()


@app.get("/api/replay")
def replay(from_seq: int, to_seq: int | None = None, symbols: str = "") -> dict:
    wanted = {s for s in symbols.split(",") if s in SYMBOLS} or None
    r = hub.replay(from_seq, to_seq, wanted)
    r["ticks"] = [public(m, replay=True) for m in r["ticks"][:2000]]
    return r


class AskBody(BaseModel):
    question: str
    use_model: bool = True


@app.post("/api/ask")
def ask_feed(body: AskBody, request: Request) -> dict:
    q = body.question.strip()
    if not q or len(q) > 300:
        raise HTTPException(400, "question must be 1 to 300 characters")
    return ask.answer(q, SESSION, body.use_model, _visitor(request))


@app.get("/api/quality")
def quality_findings() -> dict:
    return {"ticks": len(SESSION), "findings": list(FINDINGS.values())}


class ExplainBody(BaseModel):
    id: str


@app.post("/api/explain")
def explain_finding(body: ExplainBody, request: Request) -> dict:
    f = FINDINGS.get(body.id)
    if not f:
        raise HTTPException(404, "unknown finding")
    return explain.explain(f, _visitor(request))


@app.get("/api/evidence/{seq}")
def evidence(seq: int) -> dict:
    around = [t for t in SESSION if seq - 2 <= t["seq"] <= seq + 2]
    if not around:
        raise HTTPException(404, "no such sequence")
    return {"ticks": around}


@app.get("/api/eval")
def run_eval() -> dict:
    r = evaluate.run()
    r["questions"]["classes"] = {k: list(v) for k, v in r["questions"]["classes"].items()}
    return r


@app.websocket("/ws")
async def ws(sock: WebSocket) -> None:
    if len(hub.subs) >= MAX_SUBS:
        await sock.close(code=1013)
        return
    await sock.accept()
    q = sock.query_params
    wanted = {s for s in q.get("symbols", "").split(",") if s in SYMBOLS} or None
    cap = max(8, min(256, int(q.get("cap", 64) or 64)))
    sub = hub.subscribe(uuid.uuid4().hex[:8], wanted, cap)
    state = {"stall": 0.0}
    await sock.send_json({"type": "hello", "id": sub.id, "seq": hub.seq, "cap": cap,
                          "symbols": sorted(wanted or SYMBOLS)})

    async def send_replay(frm: int, to: int | None) -> None:
        r = hub.replay(frm, to, wanted)
        await sock.send_json({"type": "replay_info", "from": frm, "to": to,
                              "count": len(r["ticks"]), "truncated": r["truncated"],
                              "oldest_available": r["oldest_available"]})
        for m in r["ticks"][:2000]:
            await sock.send_json(public(m, replay=True))

    async def sender() -> None:
        while True:
            msg = await sub.q.get()
            if state["stall"]:
                wait, state["stall"] = state["stall"], 0.0
                await asyncio.sleep(wait)
            if gap := sub.take_gap():
                await sock.send_json({"type": "gap", "from": gap[0], "to": gap[1],
                                      "dropped": sub.dropped})
            await sock.send_json(public(msg, hub.record_latency(sub, msg)))

    send_task = asyncio.create_task(sender())
    try:
        if "from_seq" in q:
            await send_replay(int(q["from_seq"]), None)
        while True:
            m = json.loads(await sock.receive_text())
            if m.get("type") == "replay":
                await send_replay(int(m["from_seq"]), int(m["to_seq"]) if m.get("to_seq") else None)
            elif m.get("type") == "stall":
                state["stall"] = min(MAX_STALL_MS, max(0, int(m.get("ms", 0)))) / 1000
    except (WebSocketDisconnect, ValueError, KeyError):
        pass
    finally:
        send_task.cancel()
        hub.unsubscribe(sub.id)


app.mount("/assets", StaticFiles(directory=STATIC), name="assets")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
