from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import core

app = FastAPI(title="Marketplace payout desk")
STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")

OrderId = Annotated[str, Field(pattern=r"^o[0-9]{1,3}$")]


class Book(BaseModel):
    do: Literal["book"]
    job: Literal["j1", "j2", "j3"]
    vendor: Literal["v1", "v2", "v3", "v4"]
    gateway: Literal["card", "wallet"]


class Pay(BaseModel):
    do: Literal["pay"]
    order: OrderId
    delivery: Literal["once", "twice", "lost"]


class OnOrder(BaseModel):
    do: Literal["forge", "refund", "deliver", "payout"]
    order: OrderId


class Reconcile(BaseModel):
    do: Literal["reconcile"]


class Body(BaseModel):
    safe: bool = True
    steps: list[Book | Pay | OnOrder | Reconcile] = Field(max_length=core.MAX_STEPS)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/start")
def start():
    return {"jobs": {k: {**v, "matches": core.match(k)} for k, v in core.JOBS.items()}, "max_steps": core.MAX_STEPS}


@app.post("/api/run")
def run(body: Body):
    return core.run([s.model_dump() for s in body.steps], body.safe)
