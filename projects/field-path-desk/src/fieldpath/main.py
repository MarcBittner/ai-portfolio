from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException

from .cases import BUILDS, CASES
from .engine import BadInput, compare_builds, diagnose

LIMIT = 20_000
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


class Text(BaseModel):
    text: str = Field(max_length=LIMIT)


def sentence(code, message):
    return JSONResponse({"error": message}, status_code=code)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_, e):
    if e.errors()[0]["type"] == "string_too_long":
        return sentence(422, f"The text is too long. The limit is {LIMIT:,} characters.")
    return sentence(422, 'The field "text" is missing or not text.')


@app.exception_handler(BadInput)
async def bad_input(_, e):
    return sentence(422, str(e))


@app.exception_handler(HTTPException)
async def lost(request, e):
    if e.status_code != 404 or request.url.path.startswith("/api/"):
        return sentence(e.status_code, str(e.detail))
    return HTMLResponse('<!doctype html><html lang="en"><title>Not found</title><h1>There is no page here</h1>'
                        '<p><a href="/">Open the field path desk</a></p>', status_code=404)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/cases")
def cases():
    return {"cases": CASES, "builds": BUILDS}


@app.post("/api/diagnose")
def api_diagnose(ask: Text):
    return diagnose(ask.text)


@app.post("/api/builds")
def api_builds(ask: Text):
    return compare_builds(ask.text)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
