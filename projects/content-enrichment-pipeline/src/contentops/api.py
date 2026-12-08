from __future__ import annotations

import re
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import enrich, llm, publish, schema
from . import evaluate as ev
from .data import SEED
from .lake import Lake, LakeError

STATIC = Path(__file__).parent / "static"
MAX_BODY = 100_000
MAX_SESSIONS = 40
SID = re.compile(r"^[A-Za-z0-9_-]{6,64}$")

app = FastAPI(title="content-enrichment-pipeline", docs_url=None, redoc_url=None)
LAKES: OrderedDict[str, Lake] = OrderedDict()


class SaveIn(BaseModel):
    use_model: bool = True
    fields: dict | None = None


class PublishIn(BaseModel):
    approved_by: str = ""


class CreateIn(BaseModel):
    id: str
    doc: dict
    use_model: bool = True


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return fwd.split(",")[0].strip()


def _fresh() -> Lake:
    lake = Lake()
    for doc_id, doc in SEED.items():
        lake.create(doc_id, doc, strict=False)
    return lake


def _lake(request: Request) -> Lake:
    sid = request.headers.get("x-session", "")
    if not SID.match(sid):
        raise HTTPException(400, "x-session header required")
    if sid not in LAKES:
        LAKES[sid] = _fresh()
        while len(LAKES) > MAX_SESSIONS:
            LAKES.popitem(last=False)
    LAKES.move_to_end(sid)
    return LAKES[sid]


def _entry(lake: Lake, doc_id: str):
    try:
        return lake.get(doc_id)
    except LakeError as exc:
        raise HTTPException(404, str(exc)) from exc


def _view(lake: Lake) -> dict:
    docs = []
    for doc_id, e in lake.entries.items():
        d = e.draft
        docs.append({"id": doc_id, "title": d.get("title", ""), "category": d.get("category", ""), "rev": e.rev,
                     "tags": d.get("tags", []), "summary": d.get("summary", ""), "seoTitle": d.get("seoTitle", ""),
                     "provenance": e.provenance, "published": e.published is not None,
                     "stale": e.published_rev is not None and e.published_rev != e.rev,
                     "missing": schema.missing_for_publish(d), "errors": schema.validate(d)})
    return {"docs": docs, "events": lake.events[-12:]}


def _deliver(lake: Lake, event: dict, body: SaveIn, request: Request) -> dict:
    trace = enrich.run(lake, event, body.use_model, _visitor(request))
    if "write" in trace:
        trace["loop"] = enrich.run(lake, trace["write"], body.use_model, "")
    return {"trace": trace, "state": _view(lake)}


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": llm.enabled()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(request: Request):
    lake = _lake(request)
    return {**_view(lake), "schema": schema.ARTICLE, "subscription": enrich.SUBSCRIPTION, "model": llm.enabled()}


@app.post("/api/reset")
def reset(request: Request):
    sid = request.headers.get("x-session", "")
    if not SID.match(sid):
        raise HTTPException(400, "x-session header required")
    LAKES[sid] = _fresh()
    return _view(LAKES[sid])


@app.get("/api/docs/{doc_id}")
def get_doc(doc_id: str, request: Request):
    e = _entry(_lake(request), doc_id)
    return {"id": doc_id, "rev": e.rev, "draft": e.draft, "provenance": e.provenance}


@app.post("/api/docs")
def create(body: CreateIn, request: Request):
    lake = _lake(request)
    if not re.match(r"^[a-z0-9-]{2,40}$", body.id):
        raise HTTPException(422, "id: 2-40 lowercase letters, digits or hyphens")
    try:
        event = lake.create(body.id, body.doc)
    except LakeError as exc:
        raise HTTPException(422, str(exc)) from exc
    return _deliver(lake, event, SaveIn(use_model=body.use_model), request)


@app.post("/api/docs/{doc_id}/save")
def save(doc_id: str, body: SaveIn, request: Request):
    lake = _lake(request)
    _entry(lake, doc_id)
    try:
        event = lake.patch(doc_id, body.fields, "editor") if body.fields else lake.save(doc_id)
    except LakeError as exc:
        raise HTTPException(422, str(exc)) from exc
    return _deliver(lake, event, body, request)


@app.get("/api/docs/{doc_id}/preview")
def preview(doc_id: str, request: Request):
    e = _entry(_lake(request), doc_id)
    errs = schema.validate(e.draft)
    if errs:
        raise HTTPException(422, "; ".join(errs))
    return {"rev": e.rev, "channels": publish.channels(e.draft), "provenance": e.provenance,
            "gate": publish.gate(e, "preview")}


@app.post("/api/docs/{doc_id}/publish")
def publish_doc(doc_id: str, body: PublishIn, request: Request):
    lake = _lake(request)
    e = _entry(lake, doc_id)
    reasons = publish.gate(e, body.approved_by)
    if reasons:
        return JSONResponse({"published": False, "reasons": reasons, "state": _view(lake)}, status_code=409)
    lake.publish(doc_id)
    return {"published": True, "rev": e.published_rev, "state": _view(lake)}


@app.get("/api/delivery")
def delivery(request: Request):
    lake = _lake(request)
    return {"published": [{"id": i, "rev": e.published_rev, "channels": publish.channels(e.published)}
                          for i, e in lake.entries.items() if e.published]}


@app.get("/api/eval")
def run_eval():
    return ev.run()


@app.get("/api/pattern")
def pattern():
    return {"schema": schema.ARTICLE, "subscription": enrich.SUBSCRIPTION, "vocabulary_rules": enrich.KEYWORDS,
            "claim_rules": [label for _, label in publish.CLAIMS], "gate": ev.GATES,
            "handoff": ["schema.py: the content model as data", "enrich.py: webhook subscriber, one function per field",
                        "publish.py: channel projections and the publish gate", "evaluate.py: labelled set and regression gate"]}
