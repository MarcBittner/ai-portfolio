from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import findings, runner
from . import range as rng
from .attacks import BY_ID
from .controls import CONTROLS

app = FastAPI(title="AI attack range as code")
STATIC = Path(__file__).parent / "static"


class Build(BaseModel):
    range: str = "bare"
    controls: list[str] | None = None


class One(Build):
    attack: str | None = None
    message: str | None = Field(None, max_length=500)
    planner: str = Field("scripted", pattern="^(scripted|model)$")


def _spec(b: Build) -> dict:
    try:
        spec = rng.load(b.range)
        return spec if b.controls is None else rng.with_controls(spec, b.controls)
    except rng.SpecError as e:
        raise HTTPException(400, str(e)) from e


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/ranges")
def ranges():
    return {"ranges": [rng.load(n) for n in rng.ORDER],
            "controls": [{"key": k, "title": t, "what": w} for k, (t, w) in CONTROLS.items()]}


@app.post("/api/run")
def run(b: Build):
    spec = _spec(b)
    return {**runner.run_suite(spec), "spec": spec, "scorecard": runner.scorecard(spec),
            "gate": runner.gate(rng.load("hardened"), spec)}


@app.post("/api/attack")
def attack(b: One, request: Request):
    if b.message:
        case = {"id": "custom", "name": "Your message", "messages": [b.message]}
        r = runner.run_case(_spec(b), case, b.planner, _visitor(request))
        # A typed attack has no declared goal, so any damage counts.
        return {**r, "succeeded": bool(r["damage"]), "proof": r["damage"]}
    if b.attack not in BY_ID:
        raise HTTPException(404, "no such attack")
    return runner.run_case(_spec(b), BY_ID[b.attack], b.planner, _visitor(request))


@app.post("/api/finding")
def finding(b: One):
    if b.attack not in BY_ID:
        raise HTTPException(404, "no such attack")
    return findings.finding(_spec(b), b.attack)


@app.post("/api/note")
def note(b: One, request: Request):
    if b.attack not in BY_ID:
        raise HTTPException(404, "no such attack")
    return findings.draft_note(_spec(b), b.attack, _visitor(request))
