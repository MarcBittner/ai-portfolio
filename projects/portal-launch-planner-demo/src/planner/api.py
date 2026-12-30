from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from planner import core

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Portal launch planner")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class Team(BaseModel):
    order: list[str] = Field(max_length=20)
    engineers: int = Field(ge=1, le=20)
    reserve: int = Field(ge=0, le=80)


class Plan(Team):
    shared: list[str] = Field(max_length=20)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/data")
def data():
    return {"caps": core.CAPS, "partners": core.PARTNERS, "base": core.BASE_WEEKS, "upkeep": core.UPKEEP}


@app.post("/api/plan")
def plan(p: Plan):
    try:
        return core.plan(p.order, p.shared, p.engineers, p.reserve)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/best")
def best(t: Team):
    try:
        mix, result = core.best(t.order, t.engineers, t.reserve)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return {"shared": mix, **result}
