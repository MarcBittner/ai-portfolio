from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, semantic
from .pipeline import Warehouse

WEB = Path(__file__).parent / "web"
REQUESTS: list[str] = []
state = {}


@asynccontextmanager
async def lifespan(_app):
    state["warehouse"] = Warehouse()
    yield


app = FastAPI(title="Governed metrics desk", lifespan=lifespan)


def warehouse():
    return state["warehouse"]


class Load(BaseModel):
    feed: str


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=200)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


def overview():
    return {"status": warehouse().status, "feeds": data.FEEDS, "bridge": semantic.bridge(warehouse()),
            "metrics": {k: {"label": v["label"], "means": v["means"]} for k, v in semantic.METRICS.items()},
            "splits": {k: v["label"] for k, v in semantic.SPLITS.items()}, "requests": REQUESTS[-5:]}


@app.get("/api/overview")
def get_overview():
    return overview()


@app.post("/api/load")
def load(body: Load):
    try:
        warehouse().run(body.feed)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return overview()


@app.post("/api/reset")
def reset():
    REQUESTS.clear()
    warehouse().reset()
    return overview()


@app.get("/api/metric")
def metric(metric: str, split: str = "week", weeks: int = 4):
    try:
        return semantic.query(warehouse(), metric, split, weeks)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.post("/api/ask")
def ask(body: Question, request: Request):
    visitor = request.headers.get("x-forwarded-for", "anon").split(",")[0]
    answer = semantic.ask(warehouse(), body.question, visitor)
    if not answer["answered"]:
        REQUESTS.append(body.question)
        del REQUESTS[:-20]
    return answer
