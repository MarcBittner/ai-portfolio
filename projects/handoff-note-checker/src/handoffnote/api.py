from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import data, evals, loop, reader

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Call note checker", docs_url=None, redoc_url=None, openapi_url=None)


class Run(BaseModel):
    transcript: str = Field(min_length=1, max_length=4000)
    version: Literal["v1", "v2"] = "v2"
    invent: bool = False
    timeout: bool = False


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/calls")
def calls():
    return [{"id": c["id"], "title": c["title"], "text": c["text"]} for c in data.CALLS]


@app.post("/api/run")
def run(req: Run):
    return loop.run(req.transcript, reader.stand_in(req.version, req.invent), fail_check_once=req.timeout)


@app.get("/api/evals")
def suite():
    return evals.compare()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
