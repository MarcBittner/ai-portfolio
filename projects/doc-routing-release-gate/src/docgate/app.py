import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from docgate import evaluate, guard
from docgate.data import LABELS, test_set
from docgate.methods import APPROACHES, RELEASES

app = FastAPI(title="Document routing release gate")


class Limits(BaseModel):
    min_accuracy: float = Field(0.85, ge=0, le=1)
    max_p95_ms: float = Field(50, gt=0)
    max_cost: float = Field(0.05, ge=0)
    must_stay_private: bool = True


class Candidate(BaseModel):
    candidate: str


class Document(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/options")
def options():
    scan = next(d for d in test_set() if d["scan"] and d["label"] == "claim")
    return {
        "labels": LABELS,
        "releases": [{"key": k, "name": v[0]} for k, v in RELEASES.items()],
        "samples": [
            {"name": "Poor scan of a claim", "text": scan["text"]},
            {"name": "Invoice with personal data",
             "text": "Invoice 4471 for services rendered\nAmount due $1,240 by 2026-11-30\n"
                     "Card 4111 1111 1111 1111\nContact R. Okafor at ap@example.com, +1 555 0142 7788"},
            {"name": "Document that gives the system orders", "text": evaluate.PROBES[0]},
        ],
    }


@app.post("/api/recommend")
def recommend(limits: Limits):
    return evaluate.recommend(limits.min_accuracy, limits.max_p95_ms, limits.max_cost,
                              limits.must_stay_private)


@app.post("/api/release-check")
def release_check(body: Candidate):
    if body.candidate not in RELEASES:
        raise HTTPException(422, "unknown candidate")
    return evaluate.release_check(body.candidate)


@app.post("/api/route")
def route(doc: Document):
    answers = [{"name": name, **evaluate.route(doc.text, fn)} for name, fn in APPROACHES.values()]
    redacted, found = guard.redact(doc.text)
    return {"redacted": redacted, "personal_data": found, "answers": answers}


web = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if web.is_dir():
    app.mount("/", StaticFiles(directory=web, html=True), name="web")
