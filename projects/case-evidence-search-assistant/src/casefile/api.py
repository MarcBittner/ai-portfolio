from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from casefile import __version__, evaluate, gateway, timeline
from casefile.answer import answer, claim_is_valid
from casefile.corpus import DOC_BY_ID, DOCS
from casefile.index import CaseIndex
from casefile.store import Store

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="case-evidence-search-assistant", version=__version__)
idx = CaseIndex()
store = Store()
if not store.audit_log(1):
    for d in DOCS:
        store.audit("system", "doc.ingested", {
            "doc": d.id, "pages": len(d.pages),
            "redactions": sum(r.doc == d.id for r in idx.redactions)})

GUIDED = [
    {"label": "When did the alarm first trigger?", "note": "An amendment corrects the first report."},
    {"label": "Who is the van registered to?", "note": "Answer sits in a scanned field note."},
    {"label": "What did the neighbor see in the alley?", "note": "Two documents agree."},
    {"label": "What was the suspect's blood alcohol level?", "note": "Not in the file: abstains."},
    {"label": "Where was the suspect's phone at 23:00?", "note": "Nearby facts, wrong time: abstains."},
]


class AskBody(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    provider: str = Field(default="offline", pattern="^(offline|gateway)$")


class ResolveBody(BaseModel):
    doc: str
    page: int
    start: int
    end: int
    answer: str = Field(min_length=1, max_length=300)
    reviewer: str = Field(default="reviewer", max_length=40)


class DismissBody(BaseModel):
    reviewer: str = Field(default="reviewer", max_length=40)


class ClaimReview(BaseModel):
    question: str = Field(max_length=300)
    doc: str
    page: int
    start: int
    end: int
    action: str = Field(pattern="^(approve|correct)$")
    corrected_text: str = Field(default="", max_length=300)
    reviewer: str = Field(default="reviewer", max_length=40)


def _span_ok(doc: str, page: int, start: int, end: int) -> str:
    if doc not in DOC_BY_ID or (doc, page) not in idx.pages:
        raise HTTPException(422, "unknown document or page")
    text = idx.page_text(doc, page)
    if not (0 <= start < end <= len(text)):
        raise HTTPException(422, "span is outside the page text")
    return text[start:end]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "docs": len(DOCS), "chunks": len(idx.chunks),
            "gateway": gateway.gateway_url()}


@app.get("/guided")
def guided() -> list[dict]:
    return GUIDED


@app.get("/docs-list")
def docs_list() -> list[dict]:
    return [{"id": d.id, "title": d.title, "type": d.type, "date": d.date,
             "pages": len(d.pages), "amended_by": d.amended_by, "ocr": d.ocr or None,
             "redactions": sum(r.doc == d.id for r in idx.redactions)} for d in DOCS]


@app.get("/docs-list/{doc}/{page}")
def page(doc: str, page: int) -> dict:
    if (doc, page) not in idx.pages:
        raise HTTPException(404, "no such page")
    return {"doc": doc, "page": page, "text": idx.page_text(doc, page)}


@app.post("/ask")
def ask(body: AskBody, request: Request) -> dict:
    fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    visitor = fwd or (request.client.host if request.client else "")
    res = answer(idx, body.question, body.provider, visitor)
    res["queue_id"] = store.enqueue(res["question"]) if res["status"] == "abstained" else None
    store.audit("visitor", "question." + res["status"], {
        "question": res["question"], "provider": res["provider"]["tier"],
        "citations": [f"{c['doc']}:{c['page']}:{c['start']}-{c['end']}" for c in res["claims"]]})
    return res


@app.get("/timeline")
def get_timeline() -> list[dict]:
    return timeline.build(idx)


@app.get("/review")
def review_list() -> list[dict]:
    return store.queue()


@app.post("/review/{qid}/resolve")
def resolve(qid: int, body: ResolveBody) -> dict:
    quote = _span_ok(body.doc, body.page, body.start, body.end)
    claim = {"doc": body.doc, "page": body.page, "start": body.start, "end": body.end,
             "quote": quote}
    if not claim_is_valid(idx, claim):
        raise HTTPException(422, "citation does not match the page text")
    if not store.close(qid, "resolved", {**claim, "answer": body.answer}, body.reviewer):
        raise HTTPException(409, "queue item is not open")
    return store.get(qid) or {}


@app.post("/review/{qid}/dismiss")
def dismiss(qid: int, body: DismissBody) -> dict:
    if not store.close(qid, "dismissed", {}, body.reviewer):
        raise HTTPException(409, "queue item is not open")
    return store.get(qid) or {}


@app.post("/claims/review")
def review_claim(body: ClaimReview) -> dict:
    quote = _span_ok(body.doc, body.page, body.start, body.end)
    if body.action == "correct" and not body.corrected_text.strip():
        raise HTTPException(422, "a correction needs text")
    return store.audit(body.reviewer, "claim." + ("approved" if body.action == "approve" else "corrected"), {
        "question": body.question, "doc": body.doc, "page": body.page, "start": body.start,
        "end": body.end, "quote": quote, "corrected_text": body.corrected_text})


@app.get("/audit")
def audit() -> dict:
    return {"chain": store.verify_chain(), "entries": store.audit_log()}


@app.get("/redactions")
def redactions() -> dict:
    rows = [r.__dict__ for r in idx.redactions]
    by_type: dict[str, int] = {}
    for r in idx.redactions:
        by_type[r.type] = by_type.get(r.type, 0) + 1
    return {"policy": "Redacted before chunking, indexing or answering. Originals are not "
                      "stored; only a salted hash is kept for the audit trail.",
            "counts": by_type, "rows": rows}


@app.get("/eval")
def run_eval() -> dict:
    return evaluate.run(idx)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
