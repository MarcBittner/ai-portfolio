"""Stateless: every request is worked out again from the four exports, so visitors cannot see each other."""
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import data, rules

STATIC = Path(__file__).parent / "static"
EXPORTS = data.load()
Choice = Literal["everyone", "site", "ready"]

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


class Check(BaseModel):
    choice: Choice


class Approval(Check):
    fingerprint: str = Field(max_length=64)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/check")
def check(body: Check):
    result = rules.run(EXPORTS, body.choice)
    return {k: v for k, v in result.items() if k not in ("accounts", "today")}


@app.post("/api/approve")
def approve(body: Approval):
    try:
        return rules.approve(EXPORTS, body.choice, body.fingerprint)
    except rules.Refused as refused:
        raise HTTPException(409, str(refused)) from None


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
