"""FastAPI service and the one-page UI. State is in memory."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from gate import __version__, domain, engine, evaluate, llm

STATIC = Path(__file__).parent / "static"
BY_ID = {c["id"]: c for c in domain.CASES}
app = FastAPI(title=domain.NAME, version=__version__)
_runs: dict[str, dict] = {}
_audit: list[dict] = []
_count = 0
_eval: dict = {}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "cases": len(domain.CASES), "gateway": llm.configured()}


@app.get("/api/meta")
def meta() -> dict:
    return {"title": domain.TITLE, "tagline": domain.TAGLINE, "facts": domain.FACTS, "questions": domain.QUESTIONS}


@app.get("/api/cases")
def cases() -> list[dict]:
    return [{k: c[k] for k in ("id", "title", "blurb", "message")} for c in domain.CASES]


class RunReq(BaseModel):
    message: str = Field(min_length=1, max_length=1500)
    use_model: bool = False


def _store(out: dict) -> dict:
    global _count
    _count += 1
    out["id"] = f"r{_count}"
    _runs[out["id"]] = out
    if len(_runs) > 200:
        _runs.pop(next(iter(_runs)))
    return out


@app.post("/api/run")
def run(req: RunReq, request: Request) -> dict:
    fwd = request.headers.get("x-forwarded-for", "")
    visitor = fwd.split(",")[0].strip() or (request.client.host if request.client else "")
    return _store(engine.run(req.message, req.use_model, visitor))


class Resolve(BaseModel):
    run: str
    reviewer: str = Field(min_length=1, max_length=60)
    facts: dict[str, int | str] = {}
    note: str = Field(default="", max_length=500)


CHOICES = {"state": set(engine.STATES.values()), "reason": set(engine.REASON_WORDS), "relation": set(engine.RELATIONS.values())}


@app.post("/api/resolve")
def resolve(req: Resolve) -> dict:
    """A specialist confirms facts from the record, or writes the decision when the rule needs judgment."""
    run = _runs.get(req.run)
    if not run or run["route"] != "person":
        raise HTTPException(404, "nothing waiting under that id")
    if run.get("resolved"):
        raise HTTPException(409, "already resolved")
    if not req.reviewer.strip():
        raise HTTPException(422, "a reviewer name is required")
    facts = dict(run["facts"])
    for name, value in req.facts.items():
        if name in engine.NUMERIC:
            if not str(value).isdigit():
                raise HTTPException(422, f"{name} must be a whole number")
            value = int(value)
        elif value not in CHOICES.get(name, ()):
            raise HTTPException(422, f"bad value for {name}")
        facts[name] = {"value": value, "quote": f"confirmed by {req.reviewer.strip()}", "confirmed": True}
    out = engine.decide(run["message"], facts)
    if out["route"] == "person" and not req.note.strip():
        raise HTTPException(422, "still open: " + " ".join(out["why"]) + " Add the missing facts, or write your decision in the note.")
    run["resolved"] = True
    _audit.append({"at": time.strftime("%H:%M:%S", time.gmtime()), "run": req.run, "reviewer": req.reviewer.strip(),
                   "confirmed": sorted(req.facts), "outcome": out["answer"] or "Decided by reviewer: " + req.note.strip()})
    return {**out, "entry": _audit[-1]}


@app.get("/api/audit")
def audit() -> list[dict]:
    return _audit[-50:]


@app.get("/api/bad-readings")
def bad_readings() -> list[dict]:
    return domain.BAD_READINGS


class BadReq(BaseModel):
    id: str


@app.post("/api/bad-readings")
def try_bad(req: BadReq) -> dict:
    bad = next((b for b in domain.BAD_READINGS if b["id"] == req.id), None)
    if not bad:
        raise HTTPException(404, "unknown reading")
    message = BY_ID[bad["case"]]["message"]
    why = engine.verify(message, bad["fact"], bad["value"], bad["quote"])
    return {**bad, "message": message, "accepted": not why, "refusal": why}


@app.get("/api/eval")
def get_eval() -> dict:
    if not _eval:
        _eval.update(evaluate.run())
    return _eval


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
