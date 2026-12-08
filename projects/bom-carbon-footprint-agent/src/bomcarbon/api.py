from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import __version__, agent, evaluate, guard, llm, pipeline, store
from .cases import GUIDED_REFUSAL, SCENARIO
from .factors import BY_ID, FACTORS

app = FastAPI(title="bom-carbon-footprint-agent", version=__version__)
STATIC = Path(__file__).parent / "static"
_EVAL = evaluate.run()


def _visitor(req: Request, xff: str | None) -> str:
    return (xff or (req.client.host if req.client else "")).split(",")[0].strip()


class Analyze(BaseModel):
    sid: str = Field(min_length=4, max_length=64)
    provider: str = "offline"
    inject_fault: bool = False


class Sid(BaseModel):
    sid: str = Field(min_length=4, max_length=64)
    provider: str = "offline"


class Override(BaseModel):
    sid: str = Field(min_length=4, max_length=64)
    line_id: str
    factor_id: str
    by: str = Field(default="reviewer", max_length=40)
    reason: str = Field(min_length=3, max_length=200)


class Ask(BaseModel):
    sid: str = Field(min_length=4, max_length=64)
    question: str = Field(max_length=400)


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "llm_gateway": llm.configured()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/config")
def config():
    return {"llm_available": llm.configured(), "guided_refusal": GUIDED_REFUSAL,
            "factors": [{"id": f.id, "name": f.name, "category": f.category, "kg_co2e_per_kg": f.kg_co2e_per_kg}
                        for f in FACTORS],
            "lines": len(SCENARIO)}


@app.post("/api/analyze")
def analyze(body: Analyze, req: Request, x_forwarded_for: str | None = Header(default=None)):
    provider = body.provider if body.provider in ("offline", "llm") else "offline"
    return pipeline.analyze(body.sid, provider, _visitor(req, x_forwarded_for), body.inject_fault)


@app.post("/api/chase")
def chase(body: Sid, req: Request, x_forwarded_for: str | None = Header(default=None)):
    provider = body.provider if body.provider in ("offline", "llm") else "offline"
    return agent.chase(body.sid, provider, _visitor(req, x_forwarded_for))


@app.post("/api/override")
def override(body: Override):
    if body.factor_id not in BY_ID or body.line_id not in {l["id"] for l in SCENARIO}:
        return JSONResponse({"error": "unknown line or factor id"}, status_code=422)
    rows, _ = pipeline.build_rows(body.sid, "offline", "")
    before = next(r["factor_id"] for r in rows if r["id"] == body.line_id)
    store.set_override(body.sid, body.line_id, body.factor_id, body.by, body.reason, before)
    return {"ok": True}


@app.post("/api/ask")
def ask(body: Ask):
    g = guard.check(body.question)
    if g:
        store.log(body.sid, "refused", {"reason": g["reason"]})
        return g
    rows, _ = pipeline.build_rows(body.sid, "offline", "")
    t = pipeline.summarize(rows)
    q = body.question.lower()
    done = sorted((r for r in rows if r["kg_co2e"] is not None), key=lambda r: -r["kg_co2e"])
    if "missing" in q or "estimat" in q:
        miss = [r["id"] for r in rows if r["kg_co2e"] is None]
        est = [r["id"] for r in rows if r["mass_source"] == "estimate"]
        a = f"No mass yet: {', '.join(miss) or 'none'}. Estimated from a category default: {', '.join(est) or 'none'}."
    elif "total" in q or "footprint" in q:
        a = f"Total {t['total_kg']:g} kg CO2e over {len(done)} computed lines ({t['missing']} still missing a mass)."
    elif "biggest" in q or "largest" in q or "top" in q:
        a = "; ".join(f"{r['id']} {r['kg_co2e']:g} kg" for r in done[:3]) or "nothing computed yet"
    else:
        return {"refused": False, "answer": None, "message": "Out of scope: ask about the total, the largest "
                "lines, or what is missing or estimated. Anything else is not answered from this BOM."}
    return {"refused": False, "answer": a}


@app.get("/api/audit")
def audit(sid: str):
    return store.audit(sid)


@app.post("/api/reset")
def reset(body: Sid):
    store.reset(body.sid)
    return {"ok": True}


@app.get("/api/eval")
def eval_report():
    return _EVAL
