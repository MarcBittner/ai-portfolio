import hashlib
import json
import re
import threading
import time
import uuid
from base64 import b64encode
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from notecheck import check, gateway
from notecheck.data import VISITS

app = FastAPI(title="Visit note evidence check")
STATIC = Path(__file__).parent / "static"
JOBS: dict[str, dict] = {}
BUSY = threading.Semaphore(2)


class Turn(BaseModel):
    who: str = Field(max_length=20)
    text: str = Field(min_length=1, max_length=600)


class Line(BaseModel):
    section: Literal["S", "O", "A", "P"]
    text: str = Field(min_length=1, max_length=300)
    reason: str = Field(default="", max_length=200)


class Note(BaseModel):
    turns: list[Turn] = Field(min_length=1, max_length=80)
    lines: list[Line] = Field(min_length=1, max_length=40)
    dismissed: list[str] = Field(default=[], max_length=40)


class Signature(Note):
    signer: str = Field(min_length=1, max_length=60)


class Transcript(BaseModel):
    turns: list[Turn] = Field(min_length=1, max_length=80)


def _review(note: Note) -> dict:
    d = note.model_dump()
    return check.review(d["turns"], d["lines"], d["dismissed"])


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/visits")
def visits():
    return [{"id": k, "title": v["title"], "turns": v["turns"], "note": v["note"]} for k, v in VISITS.items()]


@app.post("/api/check")
def run_check(note: Note):
    return _review(note)


@app.post("/api/sign")
def sign(note: Signature):
    r = _review(note)
    if not note.signer.strip():
        raise HTTPException(422, [{"loc": ["body", "signer"], "msg": "type your name"}])
    if not r["can_sign"]:
        why = [f"line {i + 1} is not resolved" for i in r["open_lines"]]
        why += [f"{m['term']} is missing from the note" for m in r["left_out"]]
        raise HTTPException(409, "; ".join(why))
    body = "\n".join(f"{check.SECTIONS[ln['section']]}: {ln['text']}"
                     + (f" [kept by signer: {ln['reason']}]" if ln["reason"] else "") for ln in r["lines"])
    when = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    doc = {"resourceType": "DocumentReference", "status": "current", "docStatus": "final",
           "type": {"coding": [{"system": "http://loinc.org", "code": "11506-3", "display": "Progress note"}]},
           "date": when, "author": [{"display": note.signer.strip()}],
           "content": [{"attachment": {"contentType": "text/plain", "data": b64encode(body.encode()).decode()}}]}
    return {"signed_by": note.signer.strip(), "at": when, "text": body,
            "codes": [c for c in r["codes"] if c["ready"]],
            "digest": hashlib.sha256(json.dumps(doc, sort_keys=True).encode()).hexdigest()[:16], "fhir": doc}


SYSTEM = ("You write a clinical visit note from a transcript. Use only what was said. Answer with 4 to 8 lines, "
          "each starting with S:, O:, A: or P: followed by one short sentence. No other text.")


def parse_draft(text: str) -> list[dict]:
    """One note line per sentence: a small model often puts every section on one line."""
    parts = re.split(r"(?<![A-Za-z])([SOAP]):\s*", text)
    return [{"section": section, "text": sentence.strip(" -*\n")[:300]}
            for section, chunk in zip(parts[1::2], parts[2::2], strict=True)
            for sentence in re.split(r"(?<=[.?!])\s+|\n", chunk) if re.search(r"[A-Za-z]", sentence)][:20]


def _draft(job: str, prompt: str):
    try:
        r = gateway.chat(SYSTEM, prompt, visitor=job)
        lines = parse_draft(r["text"])
        if not lines:
            raise RuntimeError("the model did not answer in the note format")
        JOBS[job] = {"state": "done", "lines": lines, "model": r["label"] or r["model"], "ms": r["ms"]}
    except RuntimeError as e:
        JOBS[job] = {"state": "failed", "error": str(e)}
    finally:
        BUSY.release()


@app.post("/api/draft")
def draft(t: Transcript):
    if not gateway.URL:
        raise HTTPException(503, "no model is connected to this copy")
    if not BUSY.acquire(blocking=False):
        raise HTTPException(429, "the model is busy, try again in a minute")
    while len(JOBS) > 50:
        JOBS.pop(next(iter(JOBS)), None)
    job = uuid.uuid4().hex
    JOBS[job] = {"state": "running"}
    threading.Thread(target=_draft, args=(job, "\n".join(f"{x.who}: {x.text}" for x in t.turns)), daemon=True).start()
    return {"job": job}


@app.get("/api/draft/{job}")
def draft_job(job: str):
    if job not in JOBS:
        raise HTTPException(404, "no such draft")
    return JOBS[job]
