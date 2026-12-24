import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import assist, defect, export, sample
from .judge import judge
from .module import TooMuchWork
from .systems import BUILD_NOTES
from .workspace import Workspace, plain

MAX_BODY = 400_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
app = FastAPI(title="False pass test bench")


class Strengthen(BaseModel):
    workspace: Workspace
    requirement: str
    test: str | None = None


class Defect(BaseModel):
    workspace: Workspace
    test: str


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return JSONResponse({"detail": "Send the size of the request."}, 411)
        if int(length) > MAX_BODY:
            return JSONResponse({"detail": "This workspace is too large."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    return JSONResponse({"detail": plain(e.errors())}, 422)


@app.exception_handler(TooMuchWork)
async def too_much(_: Request, e: TooMuchWork):
    return JSONResponse({"detail": str(e)}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return {"workspace": sample.workspace(), "builds": [{"id": k, "note": v} for k, v in BUILD_NOTES.items()]}


@app.post("/api/run")
def run_all(ws: Workspace) -> dict:
    return judge(ws.model_dump())


def _answer(work, *args) -> dict:
    try:
        return work(*args)
    except KeyError as e:
        raise HTTPException(422, f"There is no {e.args[0]} in this workspace.") from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None


@app.post("/api/strengthen")
def strengthen(body: Strengthen) -> dict:
    return _answer(assist.strengthen, body.workspace.model_dump(), body.requirement, body.test)


@app.post("/api/defect")
def defect_report(body: Defect) -> dict:
    return _answer(defect.report, body.workspace.model_dump(), body.test)


@app.post("/api/export/matrix.csv")
def matrix(ws: Workspace) -> Response:
    data = ws.model_dump()
    return Response(export.matrix_csv(data, judge(data)), media_type="text/csv")


@app.post("/api/export/junit.xml")
def junit(ws: Workspace) -> Response:
    return Response(export.junit_xml(judge(ws.model_dump())), media_type="application/xml")


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
