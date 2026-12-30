"""Stateless: the browser holds its own weights and joins, so one visitor never changes another's page."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import core, llm
from .data import TODAY

app = FastAPI(title="Signal to play desk")
STATIC = Path(__file__).parent / "static"
SYSTEM = ("Write a short outreach email from a shift-scheduling software seller. Use only the facts given, one sentence each, "
          "and end each of those sentences with its id in square brackets, like [s01]. No other claims, no numbers of your own, "
          "no offers. Start with 'Hi <company> team,' and end with a question starting with 'Would'.")


class Weights(BaseModel):
    product: float = Field(1.0, ge=0, le=3)
    intent: float = Field(1.0, ge=0, le=3)
    relationship: float = Field(1.0, ge=0, le=3)
    half_life: int = Field(21, ge=3, le=90)


class View(BaseModel):
    weights: Weights = Weights()
    joined: list[str] = Field(default_factory=list, max_length=20)


class Ask(View):
    account: str


class Send(Ask):
    draft: str = Field(min_length=1, max_length=900)


def _row(body: Ask) -> dict:
    rows, _ = core.rank(body.joined, body.weights.model_dump())
    for r in rows:
        if r["key"] == body.account:
            return r
    raise HTTPException(404, "unknown account")


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.post("/api/rank")
def rank(body: View) -> dict:
    rows, held = core.rank(body.joined, body.weights.model_dump())
    return {"today": TODAY, "accounts": rows, "held": held}


@app.post("/api/draft")
def draft(body: Ask, request: Request) -> dict:
    row = _row(body)
    if not row["send"]:
        raise HTTPException(409, row["why"])
    facts = [s for s in row["signals"] if s["public"] and s["kind"] in core.BASE]
    text = core.template(row, row["signals"])
    source, rejected, because = "template (no model set up)", None, []
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    try:
        reply = llm.chat(SYSTEM, f"Company: {row['name']}\n" + "\n".join(f"[{s['id']}] {s['text']}" for s in facts), visitor)
        if reply and reply.text and len(reply.text) <= 900:
            because = core.check(reply.text, row["signals"])
            if because:
                rejected, source = reply.text, "template (the model's draft failed the checks)"
            else:
                text, source = reply.text, llm.source_label(reply)
    except llm.LimitReached:
        source = "template (model limit reached)"
    return {"draft": text, "source": source, "problems": core.check(text, row["signals"]), "rejected": rejected, "because": because}


@app.post("/api/send")
def send(body: Send) -> dict:
    """Checked again here: an edit after drafting, or a changed weight, cannot slip past. Nothing is sent anywhere."""
    row = _row(body)
    if not row["send"]:
        raise HTTPException(409, row["why"])
    problems = core.check(body.draft, row["signals"])
    return {"sent": not problems, "problems": problems}
