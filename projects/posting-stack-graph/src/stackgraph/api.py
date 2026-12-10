from __future__ import annotations

import logging
import os
import sqlite3
import tempfile
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import data, extract, ingest, llm, queries

STATIC = Path(__file__).parent / "static"
log = logging.getLogger("stackgraph")
app = FastAPI(title="Posting stack graph")
_lock = threading.Lock()


def db_path() -> str:
    path = os.environ.get("DB_PATH") or str(Path(tempfile.gettempdir()) / "stackgraph.db")
    with _lock:
        if not Path(path).exists():
            data.build(path + ".new")
            os.replace(path + ".new", path)
    return path


def connect() -> sqlite3.Connection:
    return sqlite3.connect(f"file:{db_path()}?mode=ro&immutable=1", uri=True)


def known_signal(signal: str) -> str:
    if signal not in queries.KINDS:
        raise HTTPException(400, "unknown signal")
    return signal


@app.get("/health")
def health():
    return {"ok": True, "model": llm.enabled()}


@app.get("/api/overview")
def overview(signal: str = "all", tech: str = ""):
    db = connect()
    try:
        return queries.overview(db, known_signal(signal), tech)
    finally:
        db.close()


@app.get("/api/evidence")
def evidence(company: int, tech: str, signal: str = "all"):
    db = connect()
    try:
        return queries.evidence(db, known_signal(signal), company, tech)
    finally:
        db.close()


@app.get("/api/compare")
def compare(signal: str = "genai"):
    db = connect()
    try:
        return queries.compare(db, known_signal(signal))
    finally:
        db.close()


class Post(BaseModel):
    text: str = Field(min_length=10, max_length=2000)
    ai: bool = True


@app.post("/api/extract")
def extract_post(post: Post, request: Request):
    found, rejected = extract.technologies(post.text)
    out = {"rules": {"technologies": found, "rejected": rejected, "projects": extract.signals(post.text)}, "ai": None}
    if not post.ai:
        return out
    if not llm.enabled():
        out["ai"] = {"error": "No model is configured here; the rule results above are complete."}
        return out
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:64]
    try:
        reply, tier, label = llm.call(extract.PROMPT, post.text, 350, visitor)
        kept, dropped = extract.verify(extract.parse_reply(reply), post.text)
        out["ai"] = {"kept": kept, "dropped": dropped, "tier": tier, "model": label}
    except Exception:  # any gateway or parse failure falls back to the rules
        log.exception("model extraction failed")
        out["ai"] = {"error": "The model did not return a usable answer; the rule results above are complete."}
    return out


@app.get("/api/ingest")
def run_ingest(scenario: str = "healthy"):
    if scenario not in ingest.SCENARIOS:
        raise HTTPException(400, "unknown scenario")
    result = ingest.run(scenario)
    for c in result["checks"]:
        if not c["ok"]:
            log.warning("batch held: scenario=%s check=%r value=%r", scenario, c["name"], c["value"])
    return result


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
