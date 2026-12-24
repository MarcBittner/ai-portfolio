import asyncio
import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import notes, sample
from .desk import answer
from .records import CAUSES, MAX_BYTES, RecordError
from .replay import OPTIONS

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
SAMPLE = sample.build()
app = FastAPI(title="Quality spend replay desk")
slots = asyncio.Semaphore(4)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    if not request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
    return response


@app.exception_handler(RequestValidationError)
async def unreadable(request: Request, fault: RequestValidationError) -> JSONResponse:
    """The standard answer repeats the whole input, and fails on broken characters."""
    return JSONResponse({"detail": "The server could not read this input."}, 422)


class Ask(BaseModel):
    csv: str | None = Field(default=None, max_length=MAX_BYTES)
    causes: dict[str, str] = {}
    budget: int = Field(default=sample.BUDGET, ge=0, le=500)
    catch: int = Field(default=sample.CATCH, ge=0, le=100)
    costs: dict[str, Annotated[int, Field(ge=1, le=100)]] = {}
    limits: dict[str, Annotated[float, Field(ge=0, le=1000)]] = {}
    mine: dict[str, list[str]] | None = None


class Note(BaseModel):
    id: str = Field(max_length=40)
    note: str = Field(max_length=500)


class Notes(BaseModel):
    notes: list[Note] = Field(min_length=1, max_length=20)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return {"csv": SAMPLE, "options": OPTIONS, "causes": CAUSES, "budget": sample.BUDGET, "catch": sample.CATCH, "limits": sample.LIMITS,
            "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/plan")
def plan(a: Ask) -> dict:
    if unknown := [o for o in a.costs if o not in OPTIONS]:
        raise HTTPException(422, f"There is no investment {unknown[0][:40]}")
    costs = {o: a.costs.get(o, x["weeks"]) for o, x in OPTIONS.items()}
    try:
        return answer(SAMPLE if a.csv is None else a.csv, a.causes, a.budget, a.catch, costs, {**sample.LIMITS, **a.limits}, a.mine)
    except RecordError as e:
        raise HTTPException(422, str(e)) from None


@app.post("/api/read-notes")
async def read_notes(body: Notes, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:60]
    async with slots:
        return await notes.read_notes([n.model_dump() for n in body.notes], visitor)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
