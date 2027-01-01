from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.staticfiles import StaticFiles

from . import turns, view

saved: dict = {}


def state() -> dict:
    if not saved:
        saved.update(turns.load())
    return saved


@asynccontextmanager
async def lifespan(_):
    state()
    yield


app = FastAPI(title="Help button move rehearsal", lifespan=lifespan, docs_url=None, redoc_url=None)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/play")
def play(choice: int = Query(ge=1, le=3)) -> dict:
    return view.run(choice, state())


@app.get("/api/turn")
def turn(choice: int = Query(ge=1, le=3), k: int = Query(ge=0, le=119)) -> dict:
    return view.turned(choice, k)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True), name="web")
