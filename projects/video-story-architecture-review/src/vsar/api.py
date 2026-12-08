"""FastAPI service. Tenant comes from the X-Tenant header; every read and write is scoped to it."""

import os
import re
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from vsar import __version__, advisor, ask, evalrun, gateway, memo
from vsar.corpus import BUNDLES, DEFAULT_TENANT, GUIDED_QUESTIONS
from vsar.extract import VARIANTS, extract_all
from vsar.index import Index
from vsar.store import Store
from vsar.terms import BY_KEY

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="video-story-architecture-review", version=__version__)
store = Store(os.environ.get("VSAR_DB", ":memory:"))
_indexes: dict[str, Index] = {}
_claims: dict[str, list[dict]] = {}
PROJECT = "PlayReel architecture review (synthetic)"


def tenant_index(x_tenant: str | None, x_session: str | None = None) -> tuple[str, Index]:
    t = x_tenant or DEFAULT_TENANT
    if t not in BUNDLES:
        raise HTTPException(404, "unknown tenant")
    if t not in _indexes:
        _indexes[t] = Index(BUNDLES[t]())
    sess = re.sub(r"[^A-Za-z0-9]", "", x_session or "")[:24]
    return (f"{t}~{sess}" if sess else t), _indexes[t]


def visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def base_claims(tenant: str, index: Index) -> list[dict]:
    base = tenant.split("~")[0]
    if base not in _claims:
        _claims[base] = extract_all(index)
    return _claims[base]


def merged(tenant: str, index: Index) -> list[dict]:
    items = {q["key"]: q for q in store.queue(tenant)}
    out = []
    for c in base_claims(tenant, index):
        q = items.get(c["term"])
        if q and q["status"] == "corrected":
            c = {**c, "status": "corrected", "value": q["value"], "doc": q["doc"], "page": q["page"],
                 "doc_title": index.docs[q["doc"]].title if q["doc"] in index.docs else q["doc"],
                 "reviewer_note": q["note"], "reviewer_attested": True}
        elif q and q["status"] == "approved":
            c = {**c, "status": "approved"}
        elif q and q["status"] == "confirmed_absent":
            c = {**c, "status": "confirmed_absent"}
        if q:
            c = {**c, "queue_status": q["status"]}
        out.append(c)
    return out


def enqueue_open(tenant: str, claims: list[dict]) -> None:
    for c in claims:
        if c["term"] in {q["key"] for q in store.queue(tenant) if q["status"] != "open"}:
            continue
        if c["status"] in ("review", "not_found"):
            store.enqueue(tenant, c["term"], "term", c["label"], c["reason"])
        elif c["status"] == "found" and c.get("scan"):
            store.enqueue(tenant, c["term"], "scan", c["label"], "read from a scanned page; confirm against the image")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/provider")
def provider() -> dict:
    return {"gateway": gateway.configured(),
            "label": "free model gateway (answers are labelled by tier)" if gateway.configured() else "offline deterministic"}


@app.get("/api/bundle")
def bundle(x_tenant: str | None = Header(None), x_session: str | None = Header(None)) -> dict:
    t, ix = tenant_index(x_tenant, x_session)
    return {"tenant": t.split("~")[0], "project": PROJECT, "guided_questions": GUIDED_QUESTIONS if t.split("~")[0] == DEFAULT_TENANT else [],
            "docs": [{"id": d.id, "file": d.file, "title": d.title, "type": d.dtype, "date": d.date,
                      "pages": [{"scan": p.info["scan"], "rotation": p.info["rotation"],
                                 "repaired_chars": p.info["repaired_chars"], "redactions": p.redactions}
                                for p in d.pages]} for d in ix.docs.values()]}


@app.get("/api/doc/{doc_id}/page/{n}")
def page(doc_id: str, n: int, x_tenant: str | None = Header(None), x_session: str | None = Header(None)) -> dict:
    _, ix = tenant_index(x_tenant, x_session)
    d = ix.docs.get(doc_id)
    if not d or not 1 <= n <= len(d.pages):
        raise HTTPException(404, "no such page")
    p = d.pages[n - 1]
    return {"doc": doc_id, "title": d.title, "page": n, "pages": len(d.pages), "text": p.text,
            "scan": p.info["scan"], "rotation": p.info["rotation"], "repaired_chars": p.info["repaired_chars"],
            "redactions": p.redactions}


@app.post("/api/extract")
def extract(x_tenant: str | None = Header(None), x_session: str | None = Header(None)) -> dict:
    t, ix = tenant_index(x_tenant, x_session)
    enqueue_open(t, base_claims(t, ix))
    claims = merged(t, ix)
    count = lambda *s: sum(c["status"] in s for c in claims)  # noqa: E731
    return {"claims": claims, "summary": {"total": len(claims), "established": count("found", "approved", "corrected"),
                                          "routed": count("review", "not_found"), "absent_confirmed": count("confirmed_absent")}}


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    use_model: bool = False


@app.post("/api/ask")
def ask_route(body: Ask, req: Request, x_tenant: str | None = Header(None), x_session: str | None = Header(None)) -> dict:
    t, ix = tenant_index(x_tenant, x_session)
    res = ask.answer(ix, body.question, body.use_model, visitor(req))
    if res["verdict"] == "abstain":
        key = res.get("term") or "q:" + re.sub(r"[^a-z0-9]+", "-", res["question"].lower()).strip("-")[:60]
        label = BY_KEY[res["term"]].label if res.get("term") else res["question"]
        store.enqueue(t, key, "term" if res.get("term") else "question", label, res["reason"])
        res["queued"] = key
    return res


@app.get("/api/queue")
def queue(x_tenant: str | None = Header(None), x_session: str | None = Header(None)) -> dict:
    t, ix = tenant_index(x_tenant, x_session)
    hints = {c["term"]: c.get("hint") for c in base_claims(t, ix)}
    return {"items": [{**q, "hint": hints.get(q["key"])} for q in store.queue(t)]}


class Review(BaseModel):
    key: str
    action: str = Field(pattern="^(approve|correct|confirm_absent)$")
    value: str | None = Field(None, max_length=120)
    doc: str | None = None
    page: int | None = None
    note: str | None = Field(None, max_length=300)
    actor: str = Field("reviewer", max_length=40)


@app.post("/api/review")
def review(body: Review, x_tenant: str | None = Header(None), x_session: str | None = Header(None)) -> dict:
    t, ix = tenant_index(x_tenant, x_session)
    item = next((q for q in store.queue(t) if q["key"] == body.key), None)
    if not item:
        raise HTTPException(404, "no such queue item")
    claim = next((c for c in base_claims(t, ix) if c["term"] == body.key), None)
    state = claim["status"] if claim else "question"
    if body.action == "approve" and state != "found":
        raise HTTPException(422, "only an extracted value can be approved")
    if body.action == "confirm_absent" and state not in ("not_found", "question"):
        raise HTTPException(422, "absence can only be confirmed for a term with no value found")
    if body.action == "correct":
        if not body.value or not body.value.strip():
            raise HTTPException(422, "a correction needs a value")
        d = ix.docs.get(body.doc or "")
        if not d or not body.page or not 1 <= body.page <= len(d.pages):
            raise HTTPException(422, "a correction must cite an existing document and page")
    e = store.decide(t, body.key, body.action, body.actor, body.value, body.doc, body.page, body.note)
    return {"ok": True, "audit": e}


@app.get("/api/audit")
def audit(x_tenant: str | None = Header(None), x_session: str | None = Header(None)) -> dict:
    t, _ = tenant_index(x_tenant, x_session)
    return store.audit(t)


class MemoReq(BaseModel):
    use_model: bool = False


@app.get("/api/advice")
def advice(pilots: int | None = Query(None, ge=1, le=50), stories: int | None = Query(None, ge=10, le=100000),
           x_tenant: str | None = Header(None), x_session: str | None = Header(None)) -> dict:
    t, ix = tenant_index(x_tenant, x_session)
    return advisor.advise(merged(t, ix), pilots, stories)


@app.post("/api/memo")
def memo_route(body: MemoReq, req: Request, x_tenant: str | None = Header(None), x_session: str | None = Header(None)) -> dict:
    t, ix = tenant_index(x_tenant, x_session)
    open_items = [q for q in store.queue(t) if q["status"] == "open"]
    return memo.build(advisor.advise(merged(t, ix)), PROJECT, open_items, body.use_model, visitor(req))


@app.get("/api/eval")
def eval_route(variant: str = Query("full")) -> dict:
    if variant not in VARIANTS:
        raise HTTPException(422, "unknown variant")
    r = evalrun.run(variant)
    return {**r, "variants": list(VARIANTS)}


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")
