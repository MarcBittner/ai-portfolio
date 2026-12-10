from __future__ import annotations

import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse

from . import sources as S
from .evaluate import evaluate
from .pipeline import Collector, schedule
from .repair import propose

app = FastAPI(title="Source collection replay desk")
INDEX = Path(__file__).parent / "static" / "index.html"
SESSIONS: OrderedDict[str, dict] = OrderedDict()
MAX_SESSIONS = 100
LOCK = threading.Lock()
OVERNIGHT = {"notices": {"renamed", "dates"}, "registry": {"thousands"}, "warnings": {"partial"},
             "tenders": {"rate_limit", "auth"}}


def session(sid: str) -> dict:
    key = sid[:40]
    with LOCK:
        if key not in SESSIONS:
            SESSIONS[key] = {"c": Collector(), "proposals": {}, "changed": False, "lock": threading.RLock()}
            while len(SESSIONS) > MAX_SESSIONS:
                SESSIONS.popitem(last=False)
        SESSIONS.move_to_end(key)
        return SESSIONS[key]


def state(s: dict) -> dict:
    c = s["c"]
    rows = []
    for i, src in S.SOURCES.items():
        q, last = c.quality(i), c.last[i]
        over = 0 if q["fresh"] and last["ok"] else src.users
        rows.append({"id": i, "name": src.name, "kind": src.kind, "users": src.users, "value_label": src.value_label,
                     "needed_within_min": src.needed_within_min, "extractor": c.active(i)["version"],
                     "held": len(c.held(i)), "naive_wrong": c.naive_wrong[i], "impact": over, **q, **last,
                     "faults": [S.FAULTS[f] for f in c.faults[i]], "trace": c.trace(i)})
    broken = sorted((r for r in rows if not r["ok"]), key=lambda r: -r["users"])
    return {"now": c.now().strftime("%d %b %H:%M"), "changed": s["changed"], "sources": rows,
            "repair_queue": [r["id"] for r in broken], "held": sum(r["held"] for r in rows),
            "records": sum(r["records"] for r in rows), "naive_wrong": sum(r["naive_wrong"] for r in rows),
            "log": c.log}


def source_or_404(source: str) -> str:
    if source not in S.SOURCES:
        raise HTTPException(404, "unknown source")
    return source


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def get_state(x_session: str = Header("anon")):
    s = session(x_session)
    with s["lock"]:
        return state(s)


@app.post("/api/change")
def change(x_session: str = Header("anon")):
    s = session(x_session)
    with s["lock"]:
        if not s["changed"]:
            for i, f in OVERNIGHT.items():
                s["c"].faults[i] = set(f)
            s["c"].run_cycle()
            s["changed"] = True
        return state(s)


@app.post("/api/propose/{source}")
def post_propose(source: str, x_session: str = Header("anon")):
    source_or_404(source)
    s = session(x_session)
    with s["lock"]:
        try:
            p = propose(s["c"], source, visitor=x_session)
        except ValueError as e:
            raise HTTPException(409, str(e)) from e
        if p["proposal"]:
            s["proposals"][source] = p["proposal"]["spec"]
        return p


@app.post("/api/approve/{source}")
def approve(source: str, x_session: str = Header("anon")):
    source_or_404(source)
    s = session(x_session)
    with s["lock"]:
        spec = s["proposals"].pop(source, None)
        if not spec:
            raise HTTPException(409, "nothing proposed for this source")
        try:
            result = s["c"].approve(source, spec)
        except ValueError as e:
            raise HTTPException(409, str(e)) from e
        return {"replay": result, "state": state(s)}


@app.post("/api/backfill")
def backfill(x_session: str = Header("anon")):
    s = session(x_session)
    with s["lock"]:
        return {**s["c"].backfill(), "state": state(s)}


@app.post("/api/replay")
def replay(x_session: str = Header("anon")):
    s = session(x_session)
    with s["lock"]:
        return {"replay": s["c"].replay_all(), "state": state(s)}


@app.post("/api/reset")
def reset(x_session: str = Header("anon")):
    with LOCK:
        SESSIONS.pop(x_session[:40], None)
    return get_state(x_session)


@app.get("/api/schedule")
def get_schedule():
    return schedule()


@app.get("/api/eval")
def get_eval():
    return evaluate()
