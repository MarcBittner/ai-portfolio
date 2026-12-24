from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import llm, planner
from .data import SAMPLE_CSV
from .model import InventoryError, parse

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="vSphere to Azure migration planner")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class Plan(BaseModel):
    csv: str = Field(max_length=60_000)
    vnet: str = Field(default="10.60.0.0/20", max_length=40)
    mbps: int = Field(default=1000, ge=10, le=10_000)
    wave_size: int = Field(default=4, ge=1, le=20)
    holds: list[str] = Field(default_factory=list, max_length=200)


class Note(BaseModel):
    csv: str = Field(max_length=60_000)
    name: str = Field(max_length=63)


class Brief(Plan):
    wave: int = Field(ge=0, le=200)


def visitor(request: Request) -> str:
    peer = request.client.host if request.client else ""
    return request.headers.get("x-forwarded-for", peer).split(",")[0].strip()[:64]


def build(body: Plan) -> dict:
    return planner.build(body.csv, body.vnet, body.mbps, body.wave_size, body.holds)


@app.get("/")
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    return {"ok": True, "model": llm.enabled()}


@app.get("/api/sample")
def sample() -> dict:
    return {"csv": SAMPLE_CSV}


@app.post("/api/plan")
def plan(body: Plan) -> dict:
    try:
        return build(body)
    except InventoryError as exc:
        raise HTTPException(422, str(exc)) from None


@app.post("/api/note")
def note(body: Note, request: Request) -> dict:
    try:
        vm = next((v for v in parse(body.csv) if v.name == body.name), None)
    except InventoryError as exc:
        raise HTTPException(422, str(exc)) from None
    if vm is None or not vm.note:
        raise HTTPException(422, "that machine has no note")
    return llm.read_note(vm.note, visitor(request))


@app.post("/api/summary")
def summary(body: Brief, request: Request) -> dict:
    try:
        result = build(body)
        facts = planner.wave_facts(result, body.wave)
    except InventoryError as exc:
        raise HTTPException(422, str(exc)) from None
    return llm.summarise(facts, [m["name"] for m in result["machines"]], visitor(request))
