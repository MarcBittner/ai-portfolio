from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import analysis, grading, llm
from .data import ASSIGNMENTS, SUBMISSIONS

app = FastAPI(title="coursework-analysis-ta-desk")
INDEX = Path(__file__).parent / "static" / "index.html"

SYSTEM = (
    "You help a college teaching assistant write feedback to a student. Rewrite the draft so it is warm, plain and short. "
    "Keep every quoted sentence exactly as written, keep all next steps, add no facts, figures or grades."
)


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=6000)
    source: str = Field(default="", max_length=6000)


class Draft(BaseModel):
    draft: str = Field(min_length=1, max_length=4000)


def review_or_404(sid: str) -> dict:
    if not grading.submission(sid):
        raise HTTPException(404, "unknown submission")
    return grading.review(sid)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/api/assignments")
def assignments():
    return {"assignments": ASSIGNMENTS, "submissions": SUBMISSIONS}


@app.get("/api/review/{sid}")
def review(sid: str):
    rev = review_or_404(sid)
    return {**rev, "feedback": grading.template_feedback(rev)}


@app.post("/api/review/{sid}/reword")
def reword(sid: str, request: Request):
    rev = review_or_404(sid)
    base = grading.template_feedback(rev)
    try:
        reply = llm.chat(SYSTEM, base, max_tokens=300, visitor=request.client.host if request.client else "")
    except llm.Unavailable as e:
        return {"feedback": base, "source": f"code template (no live model: {e})"}
    text = reply.text.strip()
    problems = grading.check_feedback(sid, text)
    if problems:
        return {"feedback": base, "source": "code template (the model's rewrite failed the check: " + problems[0] + ")"}
    return {"feedback": text, "source": f"live model, {reply.source}; passed the check"}


@app.post("/api/review/{sid}/check")
def check(sid: str, body: Draft):
    review_or_404(sid)
    return {"problems": grading.check_feedback(sid, body.draft)}


@app.post("/api/analyze")
def analyze(body: Text):
    return {"profile": analysis.profile(body.text), "redacted": analysis.redact(body.text), "unsupported": analysis.unsupported_figures(body.text, body.source) if body.source else []}


@app.get("/api/class")
def class_plan():
    return grading.class_plan()
