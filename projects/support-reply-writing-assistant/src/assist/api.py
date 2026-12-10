"""The API the dashboard and the browser extension both call. State is in memory."""

from __future__ import annotations

import io
import threading
import time
import zipfile
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from assist import __version__, evaluate, llm, model_edits, rules
from assist.complete import PhraseModel
from assist.redact import redact
from assist.samples import TICKETS
from assist.stats import Stats

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Support reply writing assistant", version=__version__)
# the extension's content script calls from whatever page the agent is on; there are no cookies or secrets to protect
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["content-type"])
app.mount("/static", StaticFiles(directory=STATIC), name="static")
phrases = PhraseModel()
stats = Stats()
_eval = evaluate.report()
# the shared model runs on a small CPU; more than two waiting calls only makes everyone slow
_model_slots = threading.Semaphore(2)


class TextReq(BaseModel):
    text: str = Field(max_length=2000)
    surface: str = "api"


class Feedback(BaseModel):
    id: str
    accepted: bool


def _ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 2)


@app.get("/")
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "gateway": llm.configured()}


@app.get("/api/tickets")
def tickets() -> list[dict]:
    return TICKETS


@app.post("/v1/complete")
def complete(req: TextReq) -> dict:
    start = time.perf_counter()
    completion = phrases.complete(req.text)
    ms = _ms(start)
    stats.request("complete", req.surface, ms)
    return {"completion": completion, "id": stats.offer("autocomplete") if completion else None, "latency_ms": ms}


@app.post("/v1/edits")
def edits(req: TextReq) -> dict:
    start = time.perf_counter()
    found = rules.suggest(req.text)
    safe, hidden = redact(req.text)
    ms = _ms(start)
    stats.request("edits", req.surface, ms, len(hidden))
    for e in found:
        e["id"] = stats.offer(e["kind"])
    return {"edits": found, "redacted_text": safe, "redactions": hidden, "latency_ms": ms}


@app.post("/v1/model-edits")
def from_model(req: TextReq, request: Request) -> dict:
    safe, hidden = redact(req.text)
    if not _model_slots.acquire(blocking=False):
        raise HTTPException(429, "The model is busy with other requests. Try again in a minute.")
    start = time.perf_counter()
    try:
        visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        reply = llm.chat(model_edits.SYSTEM, f"Reply:\n{safe}", visitor, max_tokens=220, timeout=75)
    except llm.GatewayUnavailable:
        return {"available": False, "edits": [], "rejected": [], "sent_to_model": safe,
                "note": "No model answered. The instant suggestions above do not need one."}
    finally:
        _model_slots.release()
    ms = _ms(start)
    stats.request("model", req.surface, ms)
    proposals = model_edits.parse(reply["text"])
    accepted, rejected = model_edits.verify(safe, proposals)
    placed = model_edits.place(req.text, accepted, [])
    for e in placed:
        e["id"] = stats.offer("model")
    return {"available": True, "edits": placed, "rejected": rejected, "sent_to_model": safe, "raw": reply["text"][:1200],
            "tier": reply["tier"], "model": reply["model"], "label": reply["label"], "latency_ms": ms,
            "note": "" if proposals else "The model did not return usable edits."}


# What a bad model answer looks like, so the checks can be seen working without waiting for one to happen
BAD_EDITS = [
    {"original": "you where charged twice", "replacement": "you were charged twice and we will refund you today", "reason": "friendlier"},
    {"original": "charged twice", "replacement": "charged 49 dollars twice", "reason": "more specific"},
    {"original": "[EMAIL_1]", "replacement": "your email", "reason": "shorter"},
    {"original": "we value your business", "replacement": "we appreciate you", "reason": "warmer"},
    {"original": "you where", "replacement": "you were", "reason": "grammar"},
]


@app.get("/api/bad-model-answer")
def bad_model_answer() -> dict:
    safe, _ = redact(TICKETS[0]["draft"])
    accepted, rejected = model_edits.verify(safe, BAD_EDITS)
    return {"reply": safe, "accepted": accepted, "rejected": rejected}


@app.post("/v1/feedback")
def feedback(req: Feedback) -> dict:
    if not stats.feedback(req.id, req.accepted):
        raise HTTPException(404, "unknown or already answered suggestion")
    return {"ok": True}


@app.get("/v1/stats")
def get_stats() -> dict:
    return stats.snapshot()


@app.get("/api/eval")
def get_eval() -> dict:
    return _eval


@app.get("/extension.zip")
def extension() -> Response:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted((STATIC / "extension").iterdir()):
            z.writestr(f"reply-assist-extension/{f.name}", f.read_bytes())
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"content-disposition": "attachment; filename=reply-assist-extension.zip"})
