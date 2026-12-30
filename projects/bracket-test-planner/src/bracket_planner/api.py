from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import engine

app = FastAPI(title="Bracket test planner")


class Tested(BaseModel):
    tested: list[Annotated[int, Field(ge=0, lt=engine.CATALOGUE)]] = Field(max_length=engine.START + engine.MAX_BUDGET)


class State(Tested):
    fillet: float = Field(2.0, ge=0.5, le=6.0)
    hole: float = Field(6.0, ge=4.0, le=12.0)


class Pick(Tested):
    rule: Literal["best", "unsure", "balanced"]
    count: int = Field(ge=1, le=engine.MAX_BUDGET)


class Note(Tested):
    leak_seen: bool = False


def checked(tested):
    if tested[: engine.START] != engine.start_set() or len(set(tested)) != len(tested):
        raise HTTPException(422, "tested: must be the first print followed by brackets not tested before")
    return tested


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    return {
        "start": engine.start_set(),
        "budgets": [5, 10, engine.MAX_BUDGET],
        "rules": engine.RULE_NAMES,
        "runs": engine.RUNS,
        "top": engine.TOP,
        "catalogue": [list(s) for s in engine.catalogue()[0]],
    }


@app.post("/api/state")
def state(body: State):
    tested = checked(body.tested)
    mean, sd = engine.fitted(tested).predict()
    strong = engine.catalogue()[2]
    return {
        "mean": [round(v, 2) for v in mean],
        "band": [round(1.96 * v, 2) for v in sd],
        "results": [{"id": i, "load": round(engine.measure(i), 2), "strong": i in strong} for i in tested],
        "next": {r: engine.pick(r, mean, sd, set(tested)) for r in engine.RULES},
        "coverage": engine.coverage(tested),
        "map": engine.slice_map(tested, body.fillet, body.hole),
    }


@app.post("/api/pick")
def pick(body: Pick):
    tested = checked(body.tested)
    room = engine.START + engine.MAX_BUDGET - len(tested)
    return {"chosen": engine.campaign(body.rule, min(body.count, room), tested)}


@app.get("/api/race")
def race():
    return engine.race()


@app.get("/api/leak")
def leak():
    return engine.leak()


@app.post("/api/note")
def note(body: Note):
    return {"note": engine.note(checked(body.tested), body.leak_seen)}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="static")
