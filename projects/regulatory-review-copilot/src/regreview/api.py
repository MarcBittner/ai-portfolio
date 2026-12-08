"""FastAPI app: document viewer, term extraction, guided Q&A, review queue, eval."""

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from regreview import __version__, gateway
from regreview.agents import Pipeline, to_result
from regreview.cases import CASES, GUIDED, TERMS
from regreview.corpus import DOC_BY_ID, DOCS
from regreview.evaluate import load_baseline, run_variants
from regreview.ingest import build_corpus
from regreview.search import Index
from regreview.store import Store

STATIC = Path(__file__).parent / "static"
CORPUS = build_corpus()
INDEX = Index(CORPUS)
PIPE = Pipeline(INDEX)
STORE = Store(os.environ.get("REVIEW_DB", ":memory:"))
CASE_BY_ID = {c.id: c for c in CASES}

app = FastAPI(title="regulatory-review-copilot", version=__version__)


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


class DecideIn(BaseModel):
    action: str = Field(pattern="^(approve|correct)$")
    value: str | None = Field(default=None, max_length=200)
    doc_id: str | None = None
    note: str = Field(default="", max_length=300)
    reviewer: str = Field(default="expert", max_length=40)


def _visitor(req: Request) -> str:
    return (
        (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()
    )


def _answer(question: str, engine: str, visitor: str, enqueue_kind: str = "abstained") -> dict:
    st = PIPE.run(question, engine, visitor)
    res = to_result(PIPE, st)
    try:
        if res["status"] == "abstained":
            res["queue_id"] = STORE.enqueue("abstained", question, res["reason"], None, None)
        elif enqueue_kind == "claim":
            res["queue_id"] = STORE.enqueue(
                "claim", question, "extracted term awaiting expert sign-off", res["answer"], res["citation"]
            )
    except OverflowError:
        res["queue_id"] = None
    return res


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "documents": len(DOCS), "units": len(CORPUS.units)}


@app.get("/api/config")
def config() -> dict:
    return {
        "llm_gateway": gateway.configured(),
        "guided": list(GUIDED),
        "terms": [t for t, _ in TERMS],
        "baseline": load_baseline()["overall"],
    }


@app.get("/api/docs")
def docs() -> list[dict]:
    out = []
    for d in DOCS:
        pages = [CORPUS.pages[(d.id, n)] for n in range(1, len(d.pages) + 1)]
        out.append(
            {
                "id": d.id,
                "title": d.title,
                "type": d.doc_type,
                "family": d.family,
                "version": d.version,
                "effective": d.effective,
                "pages": len(pages),
                "scan": d.scan,
                "rotation_corrected": d.rotation,
                "ocr_repairs": sum(p.ocr_repairs for p in pages),
                "redactions": {
                    k: sum(p.redactions.get(k, 0) for p in pages)
                    for k in ("SSN", "EMAIL", "PHONE")
                    if any(p.redactions.get(k) for p in pages)
                },
            }
        )
    return out


@app.get("/api/docs/{doc_id}/pages/{page}")
def page(doc_id: str, page: int) -> dict:
    info = CORPUS.pages.get((doc_id, page))
    if not info:
        raise HTTPException(404, "no such page")
    d = DOC_BY_ID[doc_id]
    return {
        "doc_id": doc_id,
        "title": d.title,
        "version": d.version,
        "page": page,
        "text": info.text,
        "sha": info.sha,
        "pages": len(d.pages),
    }


@app.post("/api/ask")
def ask(body: AskIn, req: Request) -> dict:
    return _answer(body.question.strip(), body.engine, _visitor(req))


@app.post("/api/extract")
def extract_terms(req: Request) -> dict:
    rows = []
    for term, case_id in TERMS:
        res = _answer(CASE_BY_ID[case_id].question, "offline", _visitor(req), enqueue_kind="claim")
        rows.append({"term": term, **res})
    return {"rows": rows, "found": sum(r["status"] == "answered" for r in rows), "total": len(rows)}


@app.get("/api/review")
def review() -> list[dict]:
    return STORE.queue()


@app.post("/api/review/{item}/decide")
def decide(item: int, body: DecideIn) -> dict:
    if body.action == "correct":
        if not body.value or not body.value.strip():
            raise HTTPException(422, "a correction needs a value")
        item_row = next((q for q in STORE.queue() if q["id"] == item), None)
        if item_row and not item_row["citation"] and body.doc_id not in DOC_BY_ID:
            raise HTTPException(422, "a correction to an abstained question must name the source document")
    try:
        return STORE.decide(
            item, body.action, body.value and body.value.strip(), body.note, body.reviewer, body.doc_id
        )
    except KeyError:
        raise HTTPException(404, "no such review item") from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None


@app.get("/api/audit")
def audit() -> list[dict]:
    return STORE.audit()


@app.get("/api/eval")
def evaluation() -> dict:
    extra = STORE.extra_cases()
    return {"expert_cases": len(extra), "variants": run_variants(INDEX, extra)}


@app.get("/", include_in_schema=False)
def index_page() -> FileResponse:
    return FileResponse(STATIC / "index.html")
