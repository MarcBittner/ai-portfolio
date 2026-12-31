from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from tracedrag import data, pipeline

app = FastAPI(title="Source-traced record search")
PAGE = Path(__file__).parent / "static" / "index.html"


class Setup(BaseModel):
    chunking: str = "section"
    checks: list[str] | None = None
    messages: list[str] = Field(default_factory=list, max_length=5)


class Ask(Setup):
    question: str = Field(min_length=1, max_length=300)
    role: str = "clinician"
    patient: str = ""
    access: bool = True


class Score(BaseModel):
    chunking: str = "section"
    checks: list[str] | None = None
    access: bool = True


def built(s):
    valid(s.chunking, s.checks)
    if any(len(m) > 2000 for m in getattr(s, "messages", [])):
        raise HTTPException(422, "messages: each must be 2000 characters or fewer")
    try:
        return pipeline.build(s.chunking, s.checks, getattr(s, "messages", []))
    except ValueError as e:
        raise HTTPException(422, f"messages: {e}") from None


def valid(chunking, checks):
    if chunking not in pipeline.CHUNKING:
        raise HTTPException(422, f"chunking: use one of {', '.join(pipeline.CHUNKING)}")
    if set(checks or []) - set(pipeline.CHECKS):
        raise HTTPException(422, f"checks: use any of {', '.join(pipeline.CHECKS)}")


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    return {"checks": pipeline.CHECKS, "chunking": pipeline.CHUNKING, "roles": data.ROLES,
            "patients": data.PATIENTS, "questions": data.QUESTIONS, "sample": data.HL7[4].replace("LAB-004", "LAB-100")}


@app.post("/api/load")
def load(s: Setup):
    db, version = built(s)
    held = db.execute("select id, system, patient, held, raw from record where held!='' order by rid").fetchall()
    return {"dataset": version, "feeds": pipeline.pipeline_health(db),
            "chunks": db.execute("select count(*) from chunk").fetchone()[0],
            "held": [dict(zip(("record", "system", "patient", "why", "raw"), h, strict=True)) for h in held]}


@app.post("/api/ask")
def ask(a: Ask):
    if a.role not in data.ROLES:
        raise HTTPException(422, f"role: use one of {', '.join(data.ROLES)}")
    db, version = built(a)
    return pipeline.answer(db, version, a.question, a.role, a.patient, a.access)


@app.post("/api/score")
def score(s: Score):
    valid(s.chunking, s.checks)
    return pipeline.evaluate(s.chunking, s.checks, s.access)


@app.get("/api/dataset.jsonl", response_class=PlainTextResponse)
def dataset():
    return pipeline.export()
