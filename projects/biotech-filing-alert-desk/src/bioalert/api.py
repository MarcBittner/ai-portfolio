from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

from . import enrich, llm, mcp, pipeline, store
from . import evaluate as ev
from .data import ENTITIES

STATIC = Path(__file__).parent / "static"
MAX_BODY = 20_000
KINDS = ("press_release", "sec_filing", "gov_page", "call_transcript", "registry_update")

app = FastAPI(title="biotech-filing-alert-desk", docs_url=None, redoc_url=None)


class NoteIn(BaseModel):
    use_model: bool = True


class IngestIn(BaseModel):
    text: str
    kind: str = "press_release"
    published: str = "2026-06-20T12:00Z"


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return fwd.split(",")[0].strip()


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": llm.enabled(), "items": len(store.RECORDS)}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/alerts")
def alerts(min_severity: str = "low", ticker: str = "", event: str = "", limit: int = 50):
    return {"alerts": store.search(min_severity, ticker, event, limit), "model": llm.enabled(),
            "folded": sum(1 for r in store.RECORDS.values() if r["duplicate_of"])}


@app.get("/api/stream")
async def stream(delay: float = 0.8):
    """Server-sent events: the item feed replayed in time order so the page shows a live alert stream."""
    delay = max(0.0, min(delay, 3.0))

    async def gen():
        for rec in sorted(store.RECORDS.values(), key=lambda r: r["published"]):
            yield f"data: {json.dumps(store.row(rec))}\n\n"
            await asyncio.sleep(delay)
        yield "event: end\ndata: {}\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"cache-control": "no-cache"})


@app.get("/api/items/{item_id}")
def item(item_id: str):
    rec = store.get(item_id)
    if not rec:
        raise HTTPException(404, "unknown item")
    return store.detail(rec)


@app.post("/api/items/{item_id}/note")
def note(item_id: str, body: NoteIn, request: Request):
    rec = store.get(item_id)
    if not rec:
        raise HTTPException(404, "unknown item")
    return enrich.add_note(rec, body.use_model, _visitor(request))


@app.post("/api/ingest")
def ingest(body: IngestIn):
    if body.kind not in KINDS or not body.text.strip() or len(body.text) > 4000:
        raise HTTPException(422, "kind must be one of " + ", ".join(KINDS) + "; text 1-4000 characters")
    if len(body.published) < 10 or not body.published[:4].isdigit():
        raise HTTPException(422, "published must start with an ISO date, e.g. 2026-06-20T12:00Z")
    rec = pipeline.process({"id": "pasted", "kind": body.kind, "source": "pasted", "published": body.published, "text": body.text})
    return store.detail(rec)


@app.get("/api/entities")
def entities():
    return {"entities": [{"id": i, "name": n} for i, n in ENTITIES.items()]}


@app.get("/api/eval")
def run_eval():
    return ev.run_eval()


@app.post("/mcp")
async def mcp_endpoint(request: Request):
    try:
        msg = await request.json()
    except ValueError:
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}, status_code=400)
    if not isinstance(msg, dict):
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}, status_code=400)
    out = mcp.handle(msg)
    return JSONResponse(out) if out else JSONResponse(None, status_code=202)
