from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, service


@asynccontextmanager
async def lifespan(_: FastAPI):
    service.get()
    yield


app = FastAPI(title="Weekly menu retention ranker", lifespan=lifespan)


class ColdStart(BaseModel):
    liked: list[int] = Field(min_length=1, max_length=6)
    per_cuisine: int = Field(3, ge=1, le=8)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/subscribers/{sid}")
def subscriber(sid: int = data.N_SUBS - 1, per_cuisine: int = Query(3, ge=1, le=8)):
    return service.get().subscriber(sid % data.N_SUBS, per_cuisine)


@app.get("/api/evaluation")
def evaluation():
    return service.get().evaluation()


@app.get("/api/experiment")
def experiment(per_arm: int = Query(1000, ge=50, le=data.N_SUBS // 2), seed: int = Query(1, ge=0, le=10_000)):
    return service.get().experiment(per_arm, seed)


@app.get("/api/starter-dishes")
def starter_dishes():
    return service.get().starter_dishes()


@app.post("/api/cold-start")
def cold_start(body: ColdStart):
    ids = [i for i in body.liked if 0 <= i < data.N_DISHES] or [0]
    return service.get().cold_start(ids, body.per_cuisine)
