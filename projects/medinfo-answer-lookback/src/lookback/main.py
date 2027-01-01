"""HTTP layer. The server keeps no visitor data: decisions live in the visitor's own browser."""
import os
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import compare, desk, library, model, safety, search

app = FastAPI(title="Medical information answer look-back")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
Limit = Literal["business_day", "24h"]


class OwnCase(BaseModel):
    question: str = Field(default="", max_length=4000)
    answer: str = Field(default="", max_length=4000)
    country: Literal["US", "DE", "CA"] = "US"
    day: date = date(2026, 10, 5)
    approved_text: str = Field(default="", max_length=8000)


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/desk")
def read_desk(limit: Limit = "business_day") -> dict:
    return {"now": library.DESK_TIME, "limit": limit, "product": library.PRODUCT, "countries": library.COUNTRIES,
            "severity_rule": desk.SEVERITY_RULE, "queue": [c["id"] for c in desk.queue(limit)],
            "conversations": desk.conversations(limit), "fixes": search.FIXES,
            "model": bool(os.environ.get("LLM_GATEWAY_URL")),
            "deviations": [{**d, "affected": [c["id"] for c in d["affected"]]} for d in desk.deviations()],
            "documents": [{**d, "label": library.label(d)} for d in library.DOCUMENTS]}


@app.get("/api/deviations/{key}")
def read_deviation(key: str) -> dict:
    try:
        return desk.lookback(key)
    except KeyError:
        raise HTTPException(404, "No such deviation") from None


@app.post("/api/deviations/{key}/replay/{fix}")
def replay(key: str, fix: str, decisions: desk.Decisions) -> dict:
    try:
        return desk.try_fix(key, fix, frozenset(decisions.answer_set_aside))
    except KeyError:
        raise HTTPException(404, "No such deviation or fix") from None


@app.post("/api/deviations/{key}/close")
def close(key: str, decisions: desk.Decisions) -> dict:
    for why in [*decisions.answer_set_aside.values(), *decisions.safety_set_aside.values()]:
        if not 10 <= len(why.strip()) <= 300:
            raise HTTPException(422, "A finding is set aside only with a reason of 10 to 300 characters")
    try:
        return desk.close(key, decisions)
    except KeyError:
        raise HTTPException(404, "No such deviation") from None


@app.post("/api/check")
def check(case: OwnCase) -> dict:
    if not case.question.strip() and not case.answer.strip():
        raise HTTPException(422, "Paste the doctor's message, the answer, or both")
    if case.approved_text.strip():
        docs = [{"id": "Your text", "version": None, "title": "Your approved text",
                 "sentences": safety.sentences(case.approved_text), "must": []}]
    else:
        docs = library.in_force(case.country, case.day.isoformat())
    return {"check": compare.check(case.answer, case.question, docs), "safety": safety.screen(case.question),
            "against": "your approved text" if case.approved_text.strip()
            else f"the {library.PRODUCT} responses in force in {library.COUNTRIES[case.country]} on "
                 f"{desk.day_text(case.day)}" if docs else f"nothing: no approved response was in force in "
                 f"{library.COUNTRIES[case.country]} on {desk.day_text(case.day)}"}


@app.post("/api/second-read")
def second_read(message: Message) -> dict:
    return model.second_read(message.text)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
