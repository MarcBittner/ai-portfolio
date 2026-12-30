from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from labbench import labs, script

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="AI for DevOps lab bench", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class Answer(BaseModel):
    answer: str = Field(max_length=labs.MAX_ANSWER)


class Test(BaseModel):
    strict: bool = True
    answer: str = Field(default="", max_length=labs.MAX_ANSWER)


class Script(BaseModel):
    text: str = Field(max_length=20000)


def known(lab: str) -> str:
    if lab not in labs.LABS:
        raise HTTPException(404, "no such lab")
    return lab


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/labs")
def all_labs():
    return {
        "labs": {k: {key: v[key] for key in ("title", "task", "starter", "reference")} for k, v in labs.LABS.items()},
        "commands": labs.SHOWN,
        "script": script.SAMPLE,
    }


@app.post("/api/labs/{lab}/grade")
def grade(lab: str, body: Answer):
    try:
        return labs.grade(known(lab), body.answer)
    except labs.BadAnswer as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/labs/{lab}/test")
def test(lab: str, body: Test):
    return labs.test_lab(known(lab), body.strict, body.answer)


@app.get("/api/labs/{lab}/spec.md", response_class=PlainTextResponse)
def spec(lab: str):
    return PlainTextResponse(labs.spec_markdown(known(lab)), media_type="text/markdown; charset=utf-8")


@app.post("/api/script")
def review(body: Script):
    return script.review(body.text)
