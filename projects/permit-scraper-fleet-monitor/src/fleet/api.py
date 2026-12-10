"""HTTP API and the one page. State is in memory, one fleet per browser session."""

from __future__ import annotations

import os
from collections import OrderedDict
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, HTMLResponse

from . import agent, portals, scrape
from .evaluate import evaluate

app = FastAPI(title="Permit scraper fleet monitor")
STATIC = Path(__file__).parent / "static"
SESSIONS: OrderedDict[str, dict] = OrderedDict()
LOCK = Lock()
MAX_SESSIONS = 300


def session(sid: str) -> dict:
    sid = (sid or "anonymous")[:64]
    with LOCK:
        if sid not in SESSIONS:
            SESSIONS[sid] = {"night": False, "specs": {c: scrape.baseline_spec(c) for c in portals.COUNTIES},
                             "proposals": {}, "log": [], "version": {c: 1 for c in portals.COUNTIES}}
            while len(SESSIONS) > MAX_SESSIONS:
                SESSIONS.popitem(last=False)
        SESSIONS.move_to_end(sid)
        return SESSIONS[sid]


def known(county: str) -> str:
    if county not in portals.COUNTIES:
        raise HTTPException(404, "unknown county")
    return county


def change_for(state: dict, county: str) -> str:
    return portals.OVERNIGHT.get(county, "none") if state["night"] else "none"


def fleet(state: dict) -> dict:
    scrapers = []
    for county, (name, _, _) in portals.COUNTIES.items():
        res, rows = scrape.run(county, state["specs"][county], change_for(state, county))
        checks = scrape.contract(county, res.status, rows)
        ok = scrape.passed(checks)
        # What a "HTTP 200 and some rows" monitor would have let through.
        silent = not ok and res.status == 200 and bool(rows)
        scrapers.append({"county": county, "name": name, "ok": ok, "rows": len(rows),
                         "version": state["version"][county], "checks": checks, "silent": silent,
                         "bad_rows": agent.bad_rows(county, rows)})
    return {"night": state["night"], "scrapers": scrapers, "log": state["log"][::-1],
            "loaded": sum(s["rows"] for s in scrapers if s["ok"]),
            "held": sum(s["rows"] for s in scrapers if not s["ok"]),
            "wrong_held": sum(s["bad_rows"] for s in scrapers if s["silent"]),
            "red": sum(not s["ok"] for s in scrapers)}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta():
    return {"gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/api/fleet")
def get_fleet(x_session: str = Header("")):
    return fleet(session(x_session))


@app.post("/api/overnight")
def overnight(x_session: str = Header("")):
    state = session(x_session)
    if not state["night"]:
        state["night"] = True
        state["log"].append("Nightly run: county sites changed under the scrapers.")
    return fleet(state)


@app.post("/api/reset")
def reset(x_session: str = Header("")):
    with LOCK:
        SESSIONS.pop((x_session or "anonymous")[:64], None)
    return fleet(session(x_session))


@app.post("/api/investigate/{county}")
def investigate(county: str, model: bool = True, x_session: str = Header("")):
    state = session(x_session)
    known(county)
    out = agent.investigate(county, state["specs"][county], change_for(state, county), use_model=model,
                            visitor=x_session)
    if out["proposal"]:
        state["proposals"][county] = out["proposal"]["spec"]
    return out


@app.post("/api/merge/{county}")
def merge(county: str, x_session: str = Header("")):
    state = session(x_session)
    known(county)
    spec = state["proposals"].get(county)
    if not spec:
        raise HTTPException(409, "no proposal to merge")
    res, rows = scrape.run(county, spec, change_for(state, county))
    if not scrape.passed(scrape.contract(county, res.status, rows)):
        raise HTTPException(409, "the proposal no longer passes the contract")
    del state["proposals"][county]
    state["specs"][county] = spec
    state["version"][county] += 1
    state["log"].append(f"{portals.COUNTIES[county][0]}: repair merged by a person (v{state['version'][county]}), "
                        f"{len(rows)} rows released.")
    return fleet(state)


@app.post("/api/reject/{county}")
def reject(county: str, x_session: str = Header("")):
    state = session(x_session)
    known(county)
    if state["proposals"].pop(county, None) is None:
        raise HTTPException(409, "no proposal to reject")
    state["log"].append(f"{portals.COUNTIES[county][0]}: repair rejected by a person; rows stay held.")
    return fleet(state)


@app.get("/portal/{county}", response_class=HTMLResponse)
def portal(county: str, x_session: str = "", s: str = ""):
    known(county)
    state = session(s)
    return portals.fetch(county, 10, change_for(state, county)).body


@app.get("/api/eval")
def get_eval():
    return evaluate()
