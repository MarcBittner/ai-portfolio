from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import db, llm, samples
from .extract import extract, verify_proposal
from .retrieve import PHRASE, ask, span

MAX_NOTES = 300
STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init()
    yield


app = FastAPI(title="Temporal memory graph", lifespan=lifespan)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=200)
    as_of: date
    known_by: date


class NewNote(BaseModel):
    body: str = Field(min_length=5, max_length=400)
    said_on: date
    use_model: bool = False


@app.get("/health")
def health():
    with db.connect() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    with db.connect() as conn:
        notes = db.notes(conn, date.max)
        rows = db.facts(conn, date.max)
    return {
        "today": str(max([n["said_on"] for n in notes.values()] + [date(2026, 12, 15)])),
        "questions": samples.QUESTIONS,
        "notes": [{**n, "said_on": str(n["said_on"])} for n in notes.values()],
        "facts": [{"subject": f["subject"], "relation": PHRASE[f["relation"]], "object": f["object"],
                   "valid": span(f), "current": f["valid_to"] is None, "note_id": f["note_id"],
                   "by": f["extracted_by"]} for f in rows],
    }


@app.post("/api/ask")
def post_ask(q: Question):
    with db.connect() as conn:
        return ask(q.question, q.as_of, db.facts(conn, q.known_by), db.notes(conn, q.known_by),
                   db.names(conn, q.known_by))


@app.post("/api/notes")
def post_note(note: NewNote, request: Request):
    body = " ".join(note.body.split())
    triples, aliases = extract(body, note.said_on)
    accepted, rejected, label = [], [], None
    if note.use_model:
        proposals, label = llm.propose(body, request.client.host if request.client else "")
        for item in proposals:
            triple, reason = verify_proposal(item, body, note.said_on)
            if triple is None:
                rejected.append({"proposal": str(item)[:200], "reason": reason})
            elif all((t.subject, t.relation, t.object) != (triple.subject, triple.relation, triple.object)
                     for t in triples + accepted):
                accepted.append(triple)
    with db.connect() as conn:
        if conn.execute("SELECT count(*) AS n FROM note").fetchone()["n"] >= MAX_NOTES:
            raise HTTPException(429, "The shared sample is full. Press Reset sample data.")
        before = {(f["id"], f["valid_to"]) for f in db.facts(conn, date.max)}
        note_id = db.add_note(conn, note.said_on, "you", body, triples, aliases, accepted)
        after = db.facts(conn, date.max)
    added = [f for f in after if f["note_id"] == note_id]
    closed = [f for f in after if f["valid_to"] and (f["id"], f["valid_to"]) not in before and f["replaced_by"] == note_id]
    return {
        "duplicate": note_id is None,
        "added": [{"subject": f["subject"], "relation": PHRASE[f["relation"]], "object": f["object"],
                   "valid": span(f), "by": f["extracted_by"]} for f in added],
        "closed": [{"subject": f["subject"], "relation": PHRASE[f["relation"]], "object": f["object"],
                    "valid": span(f)} for f in closed],
        "model": label,
        "rejected": rejected,
    }


@app.post("/api/reset")
def post_reset():
    db.reset()
    return {"ok": True}
