from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from hpct import __version__, data, engine, gateway

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="hotel-platform-control-tracker", version=__version__)


class State(BaseModel):
    overrides: dict[str, str] = Field(default_factory=dict, max_length=20)


class Ask(State):
    question: str = Field(min_length=3, max_length=300)


class Draft(State):
    id: str = Field(max_length=8)


def _answer(qid: str, overrides: dict[str, str]) -> dict:
    for a in engine.evaluate_program(overrides)["answers"]:
        if a["id"] == qid:
            return a
    raise HTTPException(404, "no such question")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "controls": len(data.CONTROLS), "evidence": len(data.EVIDENCE)}


@app.post("/api/program")
def program(body: State) -> dict:
    return engine.evaluate_program(body.overrides)


@app.post("/api/ask")
def ask(body: Ask) -> dict:
    qid = engine.route(body.question)
    if not qid:
        return {"escalated": True, "reason": "No control covers this question, so a person has to answer it."}
    return {"escalated": False, "answer": _answer(qid, body.overrides)}


@app.post("/api/draft")
def draft(body: Draft, request: Request) -> dict:
    a = _answer(body.id, body.overrides)
    system, prompt = engine.build_prompt(a)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:64]
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=120)
    except RuntimeError as e:
        return {"used": False, "text": a["text"], "tier": "none", "note": f"Model not used: {e}."}
    if g["tier"] == "offline":
        return {"used": False, "text": a["text"], "tier": "offline", "note": "No language model was available."}
    ok, why = engine.verify_draft(g["text"], a)
    note = "Passed the citation, number and over-claim checks." if ok else f"Model draft rejected: it {why}."
    return {"used": ok, "text": g["text"] if ok else a["text"], "rejected": None if ok else g["text"],
            "tier": g["tier"], "model": g["model"], "ms": g["ms"], "note": note}


@app.get("/api/eval")
def eval_report() -> dict:
    return engine.run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
