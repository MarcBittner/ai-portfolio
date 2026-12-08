import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from sqa import __version__, evaluation, gateway, store
from sqa.answer import (
    AS_OF,
    T_ANSWER,
    T_REVIEW,
    Result,
    _short,
    answer_question,
    build_prompt,
    verify_citations,
    verify_draft,
)
from sqa.kb import load_json, load_kb, load_past_answers
from sqa.retrieve import Index

STATIC = Path(__file__).parent / "static"
SECTIONS, REDACTIONS = load_kb()
INDEX = Index(SECTIONS)
PAST = load_past_answers()
QUESTIONNAIRE = load_json("questionnaire.json")
COUNTERS = {"asked": 0, "answered": 0, "needs_review": 0, "abstain": 0, "model_calls": 0,
            "drafts_rejected": 0, "citation_failures": 0}
_clock = threading.Lock()
JOBS: dict[str, dict] = {}

store.init(reset=True)
app = FastAPI(title="security-questionnaire-agent", version=__version__)


class Ask(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    use_model: bool = False


class Resolve(BaseModel):
    action: str = Field(pattern="^(approve|correct|reject)$")
    text: str = Field(default="", max_length=600)


def _library() -> list[dict]:
    return PAST + store.library()


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _model_draft(res: Result, visitor: str) -> None:
    system, prompt = build_prompt(res)
    try:
        g = gateway.chat(system, prompt, visitor)
    except RuntimeError as e:
        res.notes.append(f"Model not used: {e}. The extractive answer is shown.")
        return
    with _clock:
        COUNTERS["model_calls"] += 1
    res.model = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        res.notes.append("The gateway answered from its offline tier (no language model). Extractive answer kept.")
        return
    ok, why = verify_draft(g["text"], res)
    res.model |= {"draft": g["text"], "verified": ok, "check": why}
    res.trace.append({"stage": "model", "ms": g["ms"], "detail": f"{g['tier']} tier; check: {why}"})
    if ok:
        res.answer, res.drafted_by = g["text"], f"model ({g['tier']})"
        res.short = _short(res.question, res.answer)
    else:
        with _clock:
            COUNTERS["drafts_rejected"] += 1
        res.notes.append(f"Model draft rejected by the citation check: {why}. Extractive answer kept.")
        if g["text"].strip().upper().startswith("NOT_FOUND") and res.status == "answered":
            res.status, res.reason = "needs_review", "The model could not confirm the answer from the evidence."


def _finish(res: Result) -> dict:
    if not verify_citations(res, INDEX):
        COUNTERS["citation_failures"] += 1
        res.status, res.reason = "needs_review", "Citation check failed."
    if res.status != "answered":
        source = res.evidence[0].section_id if res.evidence else None
        store.enqueue(res.question, res.status, res.reason, res.answer, source)
        if "Added to the review queue." not in res.notes:
            res.notes.append("Added to the review queue.")
    return res.public()


def _run(question: str, use_model: bool, visitor: str) -> dict:
    res = answer_question(INDEX, question, library=_library())
    with _clock:
        COUNTERS["asked"] += 1
        COUNTERS[res.status] += 1
    out = _finish(res)
    if use_model and res.status != "abstain" and res.evidence:
        job = uuid.uuid4().hex[:12]
        JOBS[job] = {"state": "pending"}
        while len(JOBS) > 50:
            JOBS.pop(next(iter(JOBS)))

        def work():
            _model_draft(res, visitor)
            JOBS[job] = {"state": "done", "result": _finish(res)}

        threading.Thread(target=work, daemon=True).start()
        out["job"] = job
    return out


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "sections": len(SECTIONS)}


@app.get("/api/state")
def state() -> dict:
    return {"as_of": AS_OF.isoformat(), "sections": len(SECTIONS), "documents": len({s.doc for s in SECTIONS}),
            "redactions": REDACTIONS, "thresholds": {"answer": T_ANSWER, "review": T_REVIEW},
            "gateway": bool(gateway.URL), "questionnaire": QUESTIONNAIRE,
            "library": len(_library())}


@app.get("/api/kb")
def kb() -> list[dict]:
    return [{"id": s.id, "doc": s.doc, "doc_title": s.doc_title, "heading": s.heading, "text": s.text,
             "reviewed": s.reviewed.isoformat(), "stale": s.stale} for s in SECTIONS]


@app.post("/api/ask")
def ask(body: Ask, request: Request) -> dict:
    return _run(body.question.strip(), body.use_model, _visitor(request))


@app.post("/api/run-sample")
def run_sample() -> list[dict]:
    return [{"id": q["id"]} | _run(q["text"], False, "") for q in QUESTIONNAIRE["questions"]]


@app.get("/api/draft/{job}")
def draft(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.get("/api/queue")
def queue() -> dict:
    return {"open": store.open_items(), "audit": store.audit()}


@app.post("/api/queue/{qid}/resolve")
def resolve(qid: int, body: Resolve) -> dict:
    if body.action == "correct" and len(body.text.strip()) < 3:
        raise HTTPException(422, "a correction needs text")
    out = store.resolve(qid, body.action, body.text.strip(), AS_OF.isoformat())
    if not out:
        raise HTTPException(404, "no such open item")
    return out


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluation.evaluate()


@app.get("/api/eval")
def eval_report() -> dict:
    return _eval()


@app.get("/api/metrics")
def metrics() -> dict:
    return COUNTERS | {"time": int(time.time())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
