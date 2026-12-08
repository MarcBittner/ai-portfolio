"""FastAPI service. State is per browser session, in memory, and resets on restart."""

from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from farm import __version__, evalrun, llm, report
from farm.data import MAX_BLAST_FLEET_PCT, MAX_BLAST_POOLS, UTIL_FLOOR
from farm.detect import detect, noisy_tests
from farm.flaky import failure_rates, history
from farm.planner import FIELDS, Session, fleet, fmt_images
from farm.sim import simulate_all

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 200
_sessions: OrderedDict[str, Session] = OrderedDict()

app = FastAPI(title="test-farm-orchestrator", version=__version__)


def session(sid: str | None) -> Session:
    sid = (sid or "anon")[:64]
    if sid not in _sessions:
        _sessions[sid] = Session()
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return _sessions[sid]


def snapshot(s: Session) -> dict:
    run = simulate_all(s.pools)
    rows = history(s.pools)
    rates = failure_rates(rows)
    pool_of = {r.test: r.pool for r in rows}
    return {
        "run": run,
        "pools": [{**p.to_dict(), "images": fmt_images(p.images), "sim": r}
                  for p, r in zip(s.pools, run["pools"], strict=True)],
        "findings": [{k: v for k, v in f.items() if k != "cluster"} for f in detect(s.pools)],
        "tests": [{"test": t, "pool": pool_of[t], "failed": f, "runs": n}
                  for t, (f, n) in sorted(rates.items(), key=lambda kv: -kv[1][0] / kv[1][1])],
        "noisy": noisy_tests(s.pools),
        "changes": [c.to_dict() for c in s.changes.values()],
        "audit": s.audit,
        "limits": {"fleet_pct": MAX_BLAST_FLEET_PCT, "pools": MAX_BLAST_POOLS,
                   "fleet": fleet(s.pools), "util_floor": UTIL_FLOOR},
        "fields": list(FIELDS),
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "llm_gateway": llm.configured()}


@app.get("/api/state")
def state(x_session: str | None = Header(None)) -> dict:
    return snapshot(session(x_session))


@app.post("/api/analyze")
def analyze(x_session: str | None = Header(None)) -> dict:
    s = session(x_session)
    s.analyze()
    return snapshot(s)


def _act(x_session: str | None, fn_name: str, cid: str) -> dict:
    s = session(x_session)
    if cid not in s.changes:
        raise HTTPException(404, f"no change {cid}; press Analyze first")
    try:
        getattr(s, fn_name)(cid)
    except PermissionError as e:
        raise HTTPException(409, str(e)) from e
    return snapshot(s)


@app.post("/api/changes/{cid}/approve")
def approve(cid: str, x_session: str | None = Header(None)) -> dict:
    return _act(x_session, "approve", cid)


@app.post("/api/changes/{cid}/apply")
def apply(cid: str, x_session: str | None = Header(None)) -> dict:
    return _act(x_session, "apply", cid)


class Proposal(BaseModel):
    pool: str
    field: str
    to: str


@app.post("/api/propose")
def propose(p: Proposal, x_session: str | None = Header(None)) -> dict:
    s = session(x_session)
    try:
        s.propose(p.pool, p.field, p.to)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return snapshot(s)


@app.post("/api/reset")
def reset(x_session: str | None = Header(None)) -> dict:
    _sessions.pop((x_session or "anon")[:64], None)
    return snapshot(session(x_session))


@app.post("/api/report")
def run_report(request: Request, x_session: str | None = Header(None)) -> dict:
    s = session(x_session)
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return report.draft(s.pools, visitor.split(",")[0].strip())


@app.get("/api/eval")
def eval_report() -> dict:
    r = evalrun.run()
    return {"result": r, "problems": evalrun.check(r), "floors": evalrun.FLOORS,
            "markdown": evalrun.markdown(r)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
