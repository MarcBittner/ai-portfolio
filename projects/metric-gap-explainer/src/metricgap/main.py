from __future__ import annotations

import io
import zipfile
from importlib.resources import files
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints

from .desk import Desk, Refused
from .sqlmodel import LONGEST, Unsupported

HERE = files("metricgap")
Short = Annotated[str, StringConstraints(max_length=60)]

app = FastAPI(title="Metric gap explainer")
desk = Desk()


class Answers(BaseModel):
    answers: dict[Short, Short] = {}
    notices: list[Short] = []


class Page(Answers):
    left: Short = "scorecard"
    right: Short = "engagement"


class Check(BaseModel):
    sql: Annotated[str, StringConstraints(max_length=LONGEST + 1)]
    answers: dict[Short, Short] = {}


@app.exception_handler(Unsupported)
def unsupported(_: Request, e: Unsupported):
    return JSONResponse({"detail": str(e)}, 422)


@app.exception_handler(Refused)
def refused(_: Request, e: Refused):
    return JSONResponse({"detail": str(e)}, 409)


@app.exception_handler(RequestValidationError)
def unreadable(_: Request, e: RequestValidationError):
    return JSONResponse({"detail": "The request could not be read. A query may have at most 20,000 characters."}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/desk")
def opening():
    """The sample as it opens, and the example for the report check."""
    return {"answers": desk.settled, "check_sample": HERE.joinpath("reports", "check_sample.sql").read_text(),
            "tables": list(desk.engine.schema), **page(Page(answers=desk.settled))}


@app.post("/api/desk")
def page(p: Page):
    return {**desk.view(p.answers, p.notices), "bridge": desk.compare(p.left, p.right, p.answers)}


@app.post("/api/project")
def project(p: Answers):
    return desk.project(p.answers, p.notices)


@app.post("/api/project/download")
def download(p: Answers):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in desk.project(p.answers, p.notices)["files"]:
            z.writestr("benefit_use/" + f["path"], f["text"])
    return Response(out.getvalue(), media_type="application/zip", headers={
        "Cache-Control": "private, no-store", "Content-Disposition": 'attachment; filename="benefit_use_dbt.zip"'})


@app.post("/api/check")
def check(c: Check):
    return desk.check(c.sql, c.answers)


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/static", StaticFiles(directory=str(HERE / "static")), name="static")
