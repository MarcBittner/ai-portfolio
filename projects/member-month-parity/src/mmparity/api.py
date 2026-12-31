from pathlib import Path

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .compare import BadInput, compare_files, detail, run
from .jobs import Fixes

app = FastAPI(title="Member month parity")
PAGE = Path(__file__).parent / "static" / "index.html"


def _error(field, message):
    return JSONResponse({"error": {"field": field, "message": message}}, status_code=422)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    return _error(str(first["loc"][-1]), first["msg"])


@app.exception_handler(BadInput)
def bad(_: Request, exc: BadInput):
    return _error(exc.field, str(exc))


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


Partitions = Query(8, ge=2, le=64)


@app.get("/api/run")
def api_run(partitions: int = Partitions, order: bool = False, money: bool = False, spans: bool = False,
            blank: bool = False, accept_blank: bool = False):
    return run(partitions, Fixes(order, money, spans, blank), accept_blank)


@app.get("/api/detail")
def api_detail(month: str, plan: str = "", partitions: int = Partitions, order: bool = False,
               money: bool = False, spans: bool = False, blank: bool = False):
    try:
        return detail(partitions, Fixes(order, money, spans, blank), month, plan)
    except KeyError:
        return _error("month", "No row for that month and plan.")


class Files(BaseModel):
    old: str = Field(max_length=400_000)
    new: str = Field(max_length=400_000)
    keys: int = Field(2, ge=1, le=5)


@app.post("/api/compare")
def api_compare(files: Files):
    return compare_files(files.old, files.new, files.keys)
