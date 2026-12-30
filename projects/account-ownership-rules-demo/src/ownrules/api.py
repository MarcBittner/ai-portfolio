from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import data
from .rules import Rules, decide, record, summary

app = FastAPI(title="Account ownership rules", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


class Ask(BaseModel):
    rules: Rules = Rules()
    csv: str = Field("", max_length=100_000)


@app.get("/", include_in_schema=False)
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample.csv", response_class=PlainTextResponse)
def sample():
    return data.sample_csv()


@app.post("/api/apply")
def apply(ask: Ask):
    try:
        accounts = data.parse(ask.csv or data.sample_csv())
    except data.BadFile as e:
        raise HTTPException(422, str(e)) from e
    rows = decide(accounts, data.REPS, ask.rules)
    s = summary(rows, data.REPS)
    return {"rows": rows, "summary": s, "record": record(ask.rules, rows, s)}
