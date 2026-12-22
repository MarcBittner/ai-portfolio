from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from .plan import Plan
from .platform import Conflict, Desk


class Training(BaseModel):
    data: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.desk, app.state.plan = Desk(), Plan()
    yield
    app.state.desk.close()


app = FastAPI(title="Trail recommender release desk", lifespan=lifespan)


@app.exception_handler(Conflict)
def conflict(_: Request, exc: Conflict):
    return JSONResponse({"detail": str(exc)}, status_code=409)


def view() -> dict:
    desk = app.state.desk
    with desk.lock:
        state = desk.state()
        return {**state, "plan": app.state.plan.build(state)}


def act(fn, *args) -> dict:
    with app.state.desk.lock:
        fn(*args)
        return view()


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True, "week": app.state.desk.weeks[-1]}


@app.get("/api/state")
def state():
    return view()


@app.post("/api/reset")
def reset():
    with app.state.desk.lock:
        app.state.desk.reset()
        app.state.plan.reset()
        return view()


@app.post("/api/load-week")
def load_week():
    return act(app.state.desk.load_week)


@app.post("/api/convert")
def convert():
    return act(app.state.desk.convert_held)


@app.post("/api/train")
def train(body: Training):
    return act(app.state.desk.train, body.data)


@app.post("/api/evaluate")
def evaluate():
    return act(app.state.desk.evaluate)


@app.post("/api/promote")
def promote():
    return act(app.state.desk.promote)


@app.post("/api/rollback")
def rollback():
    return act(app.state.desk.rollback)


@app.post("/api/requests/{request}/up")
def up(request: str):
    return act(app.state.plan.move_up, request)


@app.post("/api/requests/{request}/privacy-review")
def privacy(request: str):
    return act(app.state.plan.approve_privacy, request)
