from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import gcode, loop

app = FastAPI(title="CNC correction loop", docs_url=None, redoc_url=None)


class Program(BaseModel):
    text: str = Field(max_length=6_000)


class Decision(BaseModel):
    action: Literal["approve", "keep", "discard"]
    note: str = Field("", max_length=200)


class Cycle(BaseModel):
    scenario: Literal["wear", "warmup", "bump", "chip"] = "wear"
    history: list[Decision] = Field(default_factory=list, max_length=40)


class Compare(BaseModel):
    parts: int = Field(40, ge=10, le=100)


@app.exception_handler(RequestValidationError)
def invalid(_request, error: RequestValidationError):
    first = error.errors()[0]
    return JSONResponse({"detail": f"{first['loc'][-1]}: {first['msg']}"}, status_code=422)


@app.get("/")
def page():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/choices")
def choices():
    return {"programs": gcode.PROGRAMS, "scenarios": loop.SCENARIOS}


@app.post("/api/read")
def read(body: Program):
    try:
        return gcode.read(body.text)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.post("/api/cycle")
def cycle(body: Cycle):
    try:
        return loop.cycle(body.scenario, [d.model_dump() for d in body.history])
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.post("/api/compare")
def compare(body: Compare):
    return loop.compare(body.parts)
