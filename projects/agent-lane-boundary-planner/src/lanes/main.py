import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, Response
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


@app.exception_handler(404)
async def not_found(request: Request, _) -> Response:
    if "text/html" not in request.headers.get("accept", ""):
        return JSONResponse({"detail": "There is nothing at this address."}, 404)
    return HTMLResponse('<!doctype html><meta name="viewport" content="width=device-width"><title>Page not found</title>'
                        '<body style="font:18px/1.5 system-ui;padding:24px"><h1>There is no page here</h1>'
                        '<p><a href="/">Open the boundary planner</a></p>', 404)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/diff-risk")
def diff_risk(d: Diff) -> dict:
    return inspect(d.diff)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
