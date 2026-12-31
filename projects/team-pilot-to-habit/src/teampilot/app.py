import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine, intake
from .data import FLOWS

WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))
app = FastAPI(title="Team pilot to habit")

Mode = Literal["person", "rule", "agent", "approve"]


class Design(BaseModel):
    flow: str
    modes: dict[str, Mode]


class OwnCase(Design):
    text: str = Field(min_length=3, max_length=600)
    ask_model: bool = False


def _checked(design: Design) -> dict:
    if design.flow not in FLOWS:
        raise HTTPException(404, "flow: unknown")
    wanted = {s["key"] for s in FLOWS[design.flow]["steps"]}
    if set(design.modes) != wanted:
        raise HTTPException(422, f"modes: give exactly {', '.join(sorted(wanted))}")
    return design.modes


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/flows")
def flows() -> dict:
    keep = ("name", "per_month", "limit", "needs", "harm", "steps")
    return {"flows": {k: {f: v[f] for f in keep} for k, v in FLOWS.items()},
            "modes": engine.MODES, "suggested": engine.SUGGESTED}


@app.post("/api/run")
def run(design: Design) -> dict:
    return engine.run(design.flow, _checked(design))


@app.post("/api/case")
def own_case(body: OwnCase) -> dict:
    modes = _checked(body)
    flaws, reader = intake.read_case(body.flow, FLOWS[body.flow], body.text, body.ask_model)
    return {"flaws": flaws, "read_by": reader, "result": engine.check_one(body.flow, modes, body.text, flaws)}


@app.post("/api/adoption")
def adoption(design: Design) -> dict:
    modes = _checked(design)
    if not engine.run(design.flow, modes)["go"]:
        raise HTTPException(409, "This design has not passed the launch check, so nobody is using it yet.")
    return engine.adoption(design.flow, modes)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")
