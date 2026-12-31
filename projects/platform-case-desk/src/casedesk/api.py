from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .parse import Bad
from .rules import analyse, ticket
from .samples import SAMPLES

LIMIT = 60_000
app = FastAPI(title="Platform case desk", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


class Case(BaseModel):
    text: str = Field(max_length=LIMIT)
    customer: str = Field(default="Northfield Ops", max_length=80)


def refused(field: str, error: str) -> JSONResponse:
    return JSONResponse({"field": field, "error": error}, status_code=422)


@app.exception_handler(RequestValidationError)
def bad_input(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    field = next((str(p) for p in first["loc"][1:] if isinstance(p, str)), "body")
    return refused(field, first["msg"])


@app.exception_handler(Bad)
def bad_evidence(_: Request, e: Bad):
    return refused("text", str(e))


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/samples")
def samples():
    return SAMPLES


@app.post("/api/analyse")
def run(body: Case):
    result = analyse(body.text)
    return {**result, "ticket": ticket(body.customer.strip() or "there", result)}
