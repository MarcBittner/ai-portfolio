"""FastAPI service: link records from fragmented sources, with a review queue and eval."""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware

from resolver import __version__, ai
from resolver.engine import Engine
from resolver.evaluate import run_eval
from resolver.sports import SportsEngine

STATIC = Path(__file__).parent / "static"
engine = Engine()
sports = SportsEngine()
app = FastAPI(title="fragmented-data-entity-resolver", version=__version__)


class Headers(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        resp = await call_next(request)
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:")
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        return resp


app.add_middleware(Headers)


class PairIn(BaseModel):
    a: str
    b: str


class DecisionIn(PairIn):
    verdict: str


def _engine(d: str = "sports") -> Engine:
    """?d=customer picks the CRM, billing and support records; the college transfer records are the default."""
    if d not in ("sports", "customer"):
        raise HTTPException(404, "unknown dataset")
    return engine if d == "customer" else sports


Data = Annotated[Engine, Depends(_engine)]


def _pair(engine: Engine, body: PairIn) -> tuple[str, str]:
    key = tuple(sorted((body.a, body.b)))
    if key not in engine.pairs or engine.pairs[key].decision != "review":
        raise HTTPException(404, "not a grey-zone pair")
    return key


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "records": len(engine.ds.records)}


@app.get("/api/status")
def status() -> dict:
    return {"gateway": bool(ai.gateway_url()), "version": __version__,
            "proposer": "gateway model with offline fallback" if ai.gateway_url()
            else "offline rule-based proposer"}


@app.get("/api/records")
def records(engine: Data) -> list[dict]:
    if engine is sports:
        return sports.records()
    out = []
    for r in engine.ds.records:
        t = engine.toks[r.id]
        out.append({"raw": asdict(r),
                    "linker": {"email": t.email and t.email[:10], "phone": t.phone and t.phone[:10],
                               "dob": sorted(x[:10] for x in t.dob), "name_bits": t.first.bit_count()
                               + t.last.bit_count(), "addr_bits": t.addr.bit_count()}})
    return out


@app.get("/api/run")
def run(engine: Data) -> dict:
    return engine.run()


@app.get("/api/transfers")
def transfers() -> list[dict]:
    return sports.transfers()


@app.get("/api/entities")
def entities(engine: Data) -> list[dict]:
    return engine.entities()


@app.get("/api/queue")
def queue(engine: Data) -> list[dict]:
    return engine.queue()


@app.post("/api/propose")
def propose(engine: Data, body: PairIn) -> dict:
    a, b = _pair(engine, body)
    engine.propose(a, b)
    return engine.view(engine.pairs[(a, b)])


@app.post("/api/decide")
def decide(engine: Data, body: DecisionIn) -> dict:
    a, b = _pair(engine, body)
    if body.verdict not in ("merge", "no_merge"):
        raise HTTPException(422, "verdict must be merge or no_merge")
    engine.decide(a, b, body.verdict)
    return engine.view(engine.pairs[(a, b)])


@app.get("/api/audit")
def audit(engine: Data) -> list[dict]:
    return engine.audit


@app.get("/api/eval")
def evaluation(engine: Data) -> dict:
    r = run_eval(engine)
    r["live_proposals"] = engine.ai_scorecard()
    return r


@app.post("/api/reset")
def reset(engine: Data) -> dict:
    engine.reset()
    return {"ok": True}


@app.get("/")
@app.get("/customer")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
