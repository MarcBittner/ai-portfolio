from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from .model import Environment
from .report import SCRIPT, design
from .rules import check
from .samples import SAMPLES

app = FastAPI(title="Suite install preflight", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


@app.exception_handler(RequestValidationError)
def bad_input(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    field = next((str(p) for p in first["loc"][1:] if isinstance(p, str)), "body")
    return JSONResponse({"field": field, "error": first["msg"]}, status_code=422)


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/samples")
def samples():
    return SAMPLES


@app.post("/api/check")
def run_check(env: Environment):
    result = check(env)
    return {**result, "note": design(env, result), "script": SCRIPT}
