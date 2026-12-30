from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import review
from .data import applicants

app = FastAPI(title="Score change check", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


class Change(BaseModel):
    inputs: list[str] = Field(default_factory=list, max_length=12)


def _checked(fn, *args):
    try:
        return fn(*args)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/inputs")
def inputs():
    return review.adds() | {"samples": review.sample_ids()}


@app.post("/api/check")
def check(change: Change):
    return _checked(review.check, change.inputs)


@app.post("/api/release")
def release(change: Change):
    # The server runs the gate again, so a page cannot release what did not pass.
    result = _checked(review.check, change.inputs)
    if not result["passed"]:
        failed = ", ".join(g["name"] for g in result["gates"] if not g["ok"])
        raise HTTPException(409, f"Not released. Failed: {failed}")
    return {"live": result["inputs"]}


@app.get("/api/applicant/{ident}")
def one(ident: int, inputs: str = Query("", max_length=200)):
    if not 0 <= ident < len(applicants()):
        raise HTTPException(404, "ident: no such applicant")
    return _checked(review.applicant, ident, [i for i in inputs.split(",") if i])
