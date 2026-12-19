from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import secrets
import time
from collections import OrderedDict
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from starlette.middleware.gzip import GZipMiddleware

from . import library, practice, signals
from .data import DEAL_BY_ID, DEALS, LIBRARY_BY_ID, PERSONA_BY_ID, PERSONAS, STAGES, TODAY, Deal

LATENCY_MS = int(os.environ.get("API_LATENCY_MS", "160"))
STREAM_MS = int(os.environ.get("STREAM_DELAY_MS", "22"))
WEB_DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
BUILD_INFO = Path(os.environ.get("BUILD_INFO", WEB_DIST / "build-info.json"))
MAX_SESSIONS = 400


@dataclass
class State:
    stages: dict[str, str] = field(default_factory=dict)
    practice: dict[str, practice.Session] = field(default_factory=dict)
    results: dict[str, dict] = field(default_factory=dict)
    drafts: int = 0


_STATES: OrderedDict[str, State] = OrderedDict()


def state_for(sid: str) -> State:
    st = _STATES.get(sid)
    if st is None:
        st = _STATES[sid] = State()
        while len(_STATES) > MAX_SESSIONS:
            _STATES.popitem(last=False)
    _STATES.move_to_end(sid)
    return st


app = FastAPI(title="Revenue Floor (synthetic demo)", docs_url=None, redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=600)


@app.middleware("http")
async def session_and_latency(request: Request, call_next):
    sid = request.cookies.get("rf_sid") or secrets.token_urlsafe(12)
    request.state.sid = sid
    t0 = time.perf_counter()
    if request.url.path.startswith("/api/") and LATENCY_MS and request.method == "GET":
        await asyncio.sleep(LATENCY_MS / 1000)
    resp = await call_next(request)
    if "rf_sid" not in request.cookies:
        resp.set_cookie("rf_sid", sid, httponly=True, samesite="lax", max_age=7200)
    resp.headers["Server-Timing"] = f"app;dur={(time.perf_counter() - t0) * 1000:.0f}"
    return resp


def st(request: Request) -> State:
    return state_for(request.state.sid)


def etagged(request: Request, payload: object, max_age: int = 0) -> Response:
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    tag = '"' + hashlib.sha1(body).hexdigest()[:16] + '"'
    headers = {"ETag": tag, "Cache-Control": f"private, max-age={max_age}, must-revalidate"}
    if request.headers.get("if-none-match") == tag:
        return Response(status_code=304, headers=headers)
    return Response(body, media_type="application/json", headers=headers)


def deal_view(d: Deal, stage: str, detail: bool = False) -> dict:
    sigs = signals.signals_for(d)
    score = signals.score_of(sigs)
    risks = sorted([s for s in sigs if s.tone == "risk"], key=lambda s: s.points)
    out = {
        "id": d.id, "account": d.account, "amount_k": d.amount_k, "stage": stage,
        "close_date": d.close_date.isoformat(), "next_step": d.next_step, "industry": d.industry,
        "locked": bool(d.locked_reason), "score": score, "label": signals.label_of(score),
        "top_risk": risks[0].label if risks else None,
    }
    if detail:
        out |= {
            "locked_reason": d.locked_reason,
            "signals": [signals.signal_dict(s) for s in sigs],
            "contacts": [c.__dict__ for c in d.contacts],
            "snippets": [{"id": s.id, "call": s.call, "day": s.day.isoformat(), "speaker": s.speaker, "side": s.side, "text": s.text}
                         for s in d.snippets],
            "base": signals.BASE,
        }
    return out


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/deals")
def deals(request: Request) -> Response:
    s = st(request)
    return etagged(request, {"as_of": TODAY.isoformat(), "items": [deal_view(d, s.stages.get(d.id, d.stage)) for d in DEALS]})


def _deal(deal_id: str) -> Deal:
    d = DEAL_BY_ID.get(deal_id)
    if not d:
        raise HTTPException(404, "No such deal")
    return d


@app.get("/api/deals/{deal_id}")
def deal(deal_id: str, request: Request) -> Response:
    d = _deal(deal_id)
    return etagged(request, deal_view(d, st(request).stages.get(d.id, d.stage), detail=True))


class StageChange(BaseModel):
    stage: str


@app.patch("/api/deals/{deal_id}")
def change_stage(deal_id: str, body: StageChange, request: Request) -> JSONResponse:
    d = _deal(deal_id)
    s = st(request)
    cur = s.stages.get(d.id, d.stage)
    if body.stage not in STAGES:
        raise HTTPException(422, "Unknown stage")
    if d.locked_reason:
        return JSONResponse({"detail": d.locked_reason, "code": "locked"}, status_code=409)
    if STAGES.index(body.stage) > STAGES.index(cur) + 1:
        return JSONResponse({"detail": f"A deal moves one stage at a time; {cur} goes to {STAGES[STAGES.index(cur) + 1]} next.",
                             "code": "skip"}, status_code=409)
    s.stages[d.id] = body.stage
    return JSONResponse(deal_view(d, body.stage))


def sse(event: str, data: object) -> bytes:
    return f"event: {event}\ndata: {json.dumps(data, separators=(',', ':'))}\n\n".encode()


async def _words(text: str, event: str = "token") -> AsyncIterator[bytes]:
    for w in re.findall(r"\S+\s*", text):
        yield sse(event, {"t": w})
        if STREAM_MS:
            await asyncio.sleep(STREAM_MS / 1000)


STREAM_HEADERS = {"Cache-Control": "no-store", "X-Accel-Buffering": "no"}


@app.post("/api/deals/{deal_id}/brief")
async def brief(deal_id: str, request: Request, embellish: bool = Query(False)) -> StreamingResponse:
    d = _deal(deal_id)
    stage = st(request).stages.get(d.id, d.stage)
    kept, removed = signals.validate_lines(d, signals.brief_lines(d, stage, embellish))

    async def gen() -> AsyncIterator[bytes]:
        yield sse("start", {"lines": len(kept)})
        for i, ln in enumerate(kept):
            yield sse("line", {"i": i, "kind": ln["kind"], "cites": ln["cites"]})
            async for chunk in _words(ln["text"]):
                yield chunk
        yield sse("done", {"removed": [{"text": r["text"], "reason": r["reason"]} for r in removed]})

    return StreamingResponse(gen(), media_type="text/event-stream", headers=STREAM_HEADERS)


def persona_view(p, s: State) -> dict:
    sess = s.practice.get(p.id)
    return {
        "id": p.id, "name": p.name, "title": p.title, "company": p.company, "difficulty": p.difficulty, "goal": p.goal,
        "opener": p.opener, "suggestions": p.suggestions, "result": s.results.get(p.id),
        "turns": [{"seller": t.seller, "buyer": t.buyer, "mood": t.mood} for t in sess.turns] if sess else [],
        "mood": sess.mood if sess else 40,
        "scorecard": practice.scorecard(sess) if sess else practice.scorecard(practice.Session(p.id)),
    }


@app.get("/api/personas")
def personas(request: Request) -> JSONResponse:
    s = st(request)
    return JSONResponse({"items": [persona_view(p, s) for p in PERSONAS], "pass_score": practice.PASS_SCORE})


def _persona(pid: str):
    p = PERSONA_BY_ID.get(pid)
    if not p:
        raise HTTPException(404, "No such persona")
    return p


class Say(BaseModel):
    text: str = Field(min_length=1, max_length=1200)


@app.post("/api/personas/{pid}/turn")
async def turn(pid: str, body: Say, request: Request) -> StreamingResponse:
    p = _persona(pid)
    s = st(request)
    if pid in s.results:
        raise HTTPException(409, "This call has been scored. Start a new call to practice again.")
    sess = s.practice.setdefault(pid, practice.Session(pid))
    t = practice.respond(sess, p, body.text.strip())

    async def gen() -> AsyncIterator[bytes]:
        yield sse("mood", {"mood": t.mood, "intents": t.intents})
        async for chunk in _words(t.buyer):
            yield chunk
        yield sse("done", {"mood": t.mood, "intents": t.intents, "scorecard": practice.scorecard(sess), "turns": len(sess.turns)})

    return StreamingResponse(gen(), media_type="text/event-stream", headers=STREAM_HEADERS)


@app.post("/api/personas/{pid}/finish")
def finish(pid: str, request: Request) -> JSONResponse:
    _persona(pid)
    s = st(request)
    sess = s.practice.get(pid)
    if not sess or not sess.turns:
        raise HTTPException(409, "Say something to the buyer before you end the call.")
    res = final_with_track(s, pid, practice.final_result(sess))
    return JSONResponse(res)


def final_with_track(s: State, pid: str, res: dict) -> dict:
    s.results[pid] = res
    res["certified_all"] = all(p.id in s.results and s.results[p.id]["passed"] for p in PERSONAS)
    return res


@app.post("/api/personas/{pid}/restart")
def restart(pid: str, request: Request) -> JSONResponse:
    _persona(pid)
    s = st(request)
    s.practice.pop(pid, None)
    s.results.pop(pid, None)
    return JSONResponse(persona_view(PERSONA_BY_ID[pid], s))


@app.get("/api/library")
def lib(request: Request, q: str = "", type: str = "", status: str = "") -> Response:
    items = library.search(q[:80], type, status)
    return etagged(request, {"total": len(items), "items": items}, max_age=0)


@app.get("/api/library/{aid}")
def lib_asset(aid: str, request: Request) -> Response:
    a = LIBRARY_BY_ID.get(aid)
    if not a:
        raise HTTPException(404, "No such asset")
    return etagged(request, a)


class DraftReq(BaseModel):
    deal_id: str
    embellish: bool = False


@app.post("/api/library/{aid}/draft")
async def lib_draft(aid: str, body: DraftReq, request: Request) -> StreamingResponse:
    a = LIBRARY_BY_ID.get(aid)
    if not a:
        raise HTTPException(404, "No such asset")
    d = _deal(body.deal_id)
    checked = library.check_sentences(a, library.draft_sentences(a, d, body.embellish))
    st(request).drafts += 1

    async def gen() -> AsyncIterator[bytes]:
        for i, x in enumerate(checked):
            yield sse("sentence", {"i": i, "kind": x["kind"]})
            async for chunk in _words(x["text"] + " "):
                yield chunk
        yield sse("done", {"sentences": [{"text": x["text"], "status": x["status"], "source": x["source"], "kind": x["kind"]}
                                         for x in checked]})

    return StreamingResponse(gen(), media_type="text/event-stream", headers=STREAM_HEADERS)


@app.post("/api/reset")
def reset(request: Request) -> dict:
    _STATES.pop(request.state.sid, None)
    return {"ok": True}


@app.get("/api/build-info")
def build_info(request: Request) -> Response:
    if BUILD_INFO.is_file():
        return etagged(request, json.loads(BUILD_INFO.read_text()))
    return etagged(request, {"available": False})


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str) -> Response:
    if path.startswith("api/"):
        raise HTTPException(404, "Not found")
    root = WEB_DIST.resolve()
    f = (root / path).resolve()
    if path and f.is_file() and root in f.parents:
        headers = {"Cache-Control": "public, max-age=31536000, immutable"} if path.startswith("assets/") else {}
        return FileResponse(f, headers=headers)
    index = root / "index.html"
    if not index.is_file():
        raise HTTPException(404, "Web build not found")
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
