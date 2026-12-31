import json
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from doorproof import prompt
from doorproof.answer import RECORDED, answer
from doorproof.score import score

DATA = prompt.ROOT / "data"
WEB: Path = prompt.ROOT / "web"
QUESTIONS = {q["id"]: q for q in json.loads((DATA / "questions.json").read_text())}
TESTS = json.loads((DATA / "testset.json").read_text())
# A live model call holds a worker for seconds; a few at a time keeps the page itself answering.
LIVE_CALLS = threading.BoundedSemaphore(4)

app = FastAPI(title="Door answer with proof", docs_url=None, redoc_url=None, openapi_url=None)


class Ask(BaseModel):
    question: str = Field(max_length=40)
    evidence: list[str] = Field(max_length=8)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/floor")
def floor():
    return {"questions": list(QUESTIONS.values()),
            "sources": {k: {**s, "width": prompt.ELEMENTS[k]["width"], "height": prompt.ELEMENTS[k]["height"]}
                        for k, s in prompt.SOURCES.items()}}


@app.post("/api/ask")
def ask(body: Ask):
    question = QUESTIONS.get(body.question)
    if question is None:
        raise HTTPException(404, "There is no such question.")
    if any(s not in question["evidence"] for s in body.evidence):
        raise HTTPException(422, "That sheet or picture does not belong to this question.")
    if not LIVE_CALLS.acquire(timeout=10):
        raise HTTPException(429, "Many people are asking at once. Press Ask again in a moment.")
    try:
        return answer(question["text"], body.evidence)
    finally:
        LIVE_CALLS.release()


@app.get("/api/test-set")
def test_set():
    return {"score": score(TESTS, RECORDED["answers"]), "model": RECORDED["model"]}


@app.get("/", include_in_schema=False)
def page():
    return FileResponse(WEB / "index.html")


app.mount("/evidence", StaticFiles(directory=prompt.ROOT / "evidence"), name="evidence")
app.mount("/web", StaticFiles(directory=WEB), name="web")
