from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, evaluate, llm, pipeline, store
from .cases import SCENARIOS
from .catalog import BY_ID, CATALOG

app = FastAPI(title="fastener-catalog-matcher", version=__version__)
WEB = Path(__file__).parent / "web"
_EVAL = evaluate.run()


def _visitor(req: Request, xff: str | None) -> str:
    return (xff or (req.client.host if req.client else "")).split(",")[0].strip()


class Analyze(BaseModel):
    sid: str = Field(min_length=4, max_length=64)
    text: str = Field(max_length=4000)
    provider: str = "offline"
    simulate_bad: bool = False


class Override(BaseModel):
    sid: str = Field(min_length=4, max_length=64)
    text: str = Field(max_length=4000)
    line: str = Field(max_length=200)
    sku: str
    by: str = Field(default="buyer", max_length=40)
    reason: str = Field(min_length=3, max_length=200)


class Sid(BaseModel):
    sid: str = Field(min_length=4, max_length=64)


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "llm_gateway": llm.configured(), "skus": len(CATALOG)}


@app.get("/api/config")
def config():
    return {"llm_available": llm.configured(), "scenarios": SCENARIOS, "skus": [{"id": s.id, "label": s.label} for s in CATALOG]}


@app.post("/api/analyze")
def analyze(body: Analyze, req: Request, x_forwarded_for: str | None = Header(default=None)):
    provider = body.provider if body.provider in ("offline", "llm") else "offline"
    return pipeline.analyze(body.sid, body.text, provider, _visitor(req, x_forwarded_for), body.simulate_bad)


@app.post("/api/override")
def override(body: Override):
    if body.sku not in BY_ID:
        store.log(body.sid, "override_rejected", {"sku": body.sku[:60]})
        return JSONResponse({"error": "unknown SKU id: overrides must name a catalog SKU"}, status_code=422)
    rows = pipeline.build_rows(body.sid, body.text)
    row = next((r for r in rows if r["text"] == body.line.strip()), None)
    if row is None or row["class"] == "refuse":
        return JSONResponse({"error": "line not found or not overridable"}, status_code=422)
    store.set_override(body.sid, row["text"], body.sku, body.by, body.reason, row["effective_sku"])
    return {"ok": True}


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


if (WEB / "assets").exists():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")
