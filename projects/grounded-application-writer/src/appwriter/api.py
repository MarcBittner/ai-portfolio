"""FastAPI app: map a posting to proof, draft grounded sentences, check any text, credit meter, eval."""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from appwriter import __version__, gateway
from appwriter.checker import check_text
from appwriter.evaluate import load_baseline, run_all
from appwriter.facts import FACTS
from appwriter.jobs import JOBS, QUESTIONS
from appwriter.ledger import Ledger
from appwriter.mapper import map_posting
from appwriter.writer import answer_lines, generate

STATIC = Path(__file__).parent / "static"
LEDGER = Ledger()
app = FastAPI(title="grounded-application-writer", version=__version__)

SAMPLE_BAD = (
    "I cut API spend by 52% with a multi-provider LLM gateway. [F4]\n"
    "I published a Manifest V3 extension to the Chrome Web Store. [F3]\n"
    "I am a world-class engineer who ships production Rust.\n"
    "I built a Kubernetes operator that autoscaled fleets of GPUs. [F2]"
)


class DraftIn(BaseModel):
    kind: str = Field(default="cover", pattern="^(cover|answer)$")
    job_id: str | None = None
    posting: str = Field(default="", max_length=3000)
    question: str = Field(default="", max_length=300)
    engine: str = Field(default="offline", pattern="^(offline|llm)$")


class CheckIn(BaseModel):
    text: str = Field(min_length=3, max_length=2000)
    posting: str = Field(default="", max_length=3000)


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "facts": len(FACTS)}


@app.get("/api/config")
def config(req: Request) -> dict:
    return {
        "llm_gateway": gateway.configured(),
        "jobs": {k: {"title": v["title"], "text": v["text"]} for k, v in JOBS.items()},
        "questions": list(QUESTIONS),
        "sample_bad": SAMPLE_BAD,
        "credits": LEDGER.balance(_visitor(req)),
        "baseline": load_baseline(),
    }


@app.get("/api/background")
def background() -> list[dict]:
    return [{"id": f.id, "text": f.text} for f in FACTS]


def _match_view(m) -> dict:
    return {"requirement": m.requirement, "fact": m.fact.id if m.fact else None,
            "fact_text": m.fact.text if m.fact else None, "score": m.score, "alternatives": m.alternatives}


@app.post("/api/map")
def map_(body: DraftIn) -> dict:
    posting = JOBS[body.job_id]["text"] if body.job_id in JOBS else body.posting
    return {"matches": [_match_view(m) for m in map_posting(posting)]}


@app.post("/api/draft")
def draft(body: DraftIn, req: Request) -> dict:
    visitor = _visitor(req)
    if body.kind == "answer":
        posting = ""
        matches = answer_lines(body.question or QUESTIONS[0])
    else:
        posting = JOBS[body.job_id]["text"] if body.job_id in JOBS else body.posting
        matches = map_posting(posting)
    d = generate(matches, posting, body.engine, visitor, LEDGER.balance(visitor))
    left = LEDGER.charge(visitor, d.cost, f"{body.kind} draft via {d.tier}")
    return {
        "matches": [_match_view(m) for m in matches], "engine": d.engine, "tier": d.tier, "label": d.label,
        "fell_back": d.fell_back, "note": d.note, "kept": d.kept, "dropped": d.dropped, "gaps": d.gaps,
        "cost": d.cost, "credits": left, "abstained": not d.kept,
    }


@app.post("/api/check")
def check(body: CheckIn) -> dict:
    vs = check_text(body.text, body.posting)
    return {"verdicts": [{"sentence": v.sentence, "ok": v.ok, "flags": v.flags, "cited": v.cited} for v in vs]}


@app.get("/api/ledger")
def ledger(req: Request) -> dict:
    v = _visitor(req)
    return {"credits": LEDGER.balance(v), "history": LEDGER.history(v)}


@app.get("/api/eval")
def evaluate() -> dict:
    return run_all()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
