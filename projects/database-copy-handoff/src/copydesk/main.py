from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .desk import run
from .scan import scan

MAX_BODY = 100_000
app = FastAPI(title="Database copy handoff", docs_url=None, redoc_url=None)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


Word = Annotated[str, Field(max_length=20)]


class Copy(Strict):
    source: Word = "Production"
    target: Word = "Test"
    now: Word = "19:10"
    prepared: Annotated[list[Word], Field(max_length=10)] = []
    copied: bool = False
    applied: Annotated[list[Word], Field(max_length=20)] = []


class Settings(Strict):
    text: Annotated[str, Field(min_length=1, max_length=20_000)]


@app.middleware("http")
async def limits(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY):
        return JSONResponse({"detail": "That is too long for this page."}, 413)
    answer = await call_next(request)
    answer.headers["cache-control"] = "private, no-store"
    return answer


@app.exception_handler(RequestValidationError)
async def invalid(request, error):
    first = error.errors()[0]
    name = ".".join(str(p) for p in first["loc"][1:]) or "request"
    return JSONResponse({"detail": f"{name}: {first['msg']}"}, 422)


@app.exception_handler(ValueError)
async def refused(request, error):
    return JSONResponse({"detail": str(error)}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/copy")
def copy(body: Copy):
    return run(**body.model_dump())


@app.post("/api/settings")
def settings(body: Settings):
    return scan(body.text)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
