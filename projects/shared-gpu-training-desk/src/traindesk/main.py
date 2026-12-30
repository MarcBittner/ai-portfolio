from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import checkpoints, note, seeds, steps

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Shared GPU training desk")

Run = Literal["starved", "tiny", "straggler"]
Change = Literal["flips", "warmup", "smooth"]
Batch = Annotated[int, Query(ge=8, le=1024)]
Loaders = Annotated[int, Query(ge=1, le=64)]
StopAt = Annotated[int, Query(ge=1, le=checkpoints.TOTAL_STEPS - 1)]
Every = Annotated[int, Query(ge=0, le=checkpoints.TOTAL_STEPS)]
SaveS = Annotated[float, Query(ge=1, le=600)]
Seeds = Annotated[int, Query(ge=2, le=8)]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/slow")
def slow(run: Run = "starved", batch: Batch | None = None, loaders: Loaders | None = None, swap: bool = False):
    return steps.compare_fix(run, batch, loaders, swap)


@app.get("/api/stop")
def stop(stop_at: StopAt = 7300, every: Every = 1000, save_s: SaveS = 30,
         stops_per_day: Annotated[float, Query(ge=0.1, le=48)] = 2):
    return checkpoints.study(stop_at, every, save_s, stops_per_day)


@app.get("/api/seeds")
def compare(change: Change = "flips", n: Seeds = 3):
    return seeds.study(change, n)


@app.get("/api/note")
def team_note(run: Run = "starved", batch: Batch = 128, loaders: Loaders = 2, swap: bool = False,
              stop_at: StopAt = 7300, every: Every = 1000, save_s: SaveS = 30,
              change: Change = "flips", n: Seeds = 3):
    return {"text": note.write(run, batch, loaders, swap, stop_at, every, save_s, change, n)}


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")
