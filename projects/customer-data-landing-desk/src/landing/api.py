from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from landing import data, engine

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Customer data landing desk")


class Answers(BaseModel):
    mapping: dict[str, str] = Field(default_factory=dict, max_length=60)
    fixes: dict[str, str] = Field(default_factory=dict, max_length=10)
    delivery: str = Field("normal", max_length=20)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/meta")
def meta():
    return {
        "customer": data.CUSTOMER, "feeds": data.FEED_NAMES, "columns": engine.proposals(),
        "rows": {f: len(r) for f, r in data.FEEDS.items()}, "fixes": data.FIXES,
        "suggested": data.SUGGESTED_MAPPING, "deliveries": data.DELIVERIES,
    }


@app.post("/api/run")
def run(answers: Answers):
    try:
        return engine.run(answers.mapping, answers.fixes, answers.delivery)
    except engine.Refused as error:
        raise HTTPException(422, str(error)) from None


@app.post("/api/handover", response_class=PlainTextResponse)
def handover(answers: Answers):
    try:
        return engine.handover(answers.mapping, answers.fixes)
    except engine.Refused as error:
        raise HTTPException(422, str(error)) from None
