import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .diffrisk import inspect

app = FastAPI(title="Agent lane boundary planner")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


class Diff(BaseModel):
    diff: str = Field(max_length=60_000)


@app.exception_handler(RequestValidationError)
async def plain_error(_, e: RequestValidationError) -> JSONResponse:
    return JSONResponse({"detail": "Paste a diff of at most 60,000 characters."}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/diff-risk")
def diff_risk(d: Diff) -> dict:
    return inspect(d.diff)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
