from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .data import FEATURES, SPECS, Warehouse, feature_sql
from .desk import Desk, Refused

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Member risk release desk")
desk = Desk(Warehouse())


class Who(BaseModel):
    who: str = Field("Team manager", min_length=1, max_length=40)


class Train(BaseModel):
    algorithm: str = "logistic"
    leaky: bool = False
    cohort: int = Field(0, ge=0, le=6)
    author: str = Field("Model author", min_length=1, max_length=40)


class Sign(Who):
    role: str


@app.exception_handler(Refused)
def refused(_: Request, exc: Refused):
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(KeyError)
def unknown(_: Request, exc: KeyError):
    return JSONResponse({"detail": "Unknown model"}, status_code=404)


def _key(key: str) -> str:
    if key not in SPECS:
        raise KeyError(key)
    return key


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/board")
def board():
    return desk.board()


@app.get("/api/dataset")
def dataset(leaky: bool = False):
    with desk.lock:
        x, names, _ = desk.wh.frame(0, leaky)
        sample = [{n: round(float(v), 2) for n, v in zip(names, row, strict=True)} for row in x[:6]]
        return {"sql": feature_sql(leaky), "rows": desk.wh.counts, "training_rows": len(x), "columns": names, "base_columns": len(FEATURES),
                "sample": sample, "leaking": desk.wh.leaking_columns(leaky)}


@app.get("/api/models/{key}")
def detail(key: str):
    return desk.detail(_key(key))


@app.get("/api/models/{key}/memo", response_class=PlainTextResponse)
def memo(key: str):
    name = f"memo-{_key(key)}.txt"
    return PlainTextResponse(desk.memo(key), headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.post("/api/models/{key}/train")
def train(key: str, body: Train):
    desk.train(_key(key), body.algorithm, body.leaky, body.cohort, body.author)
    return desk.detail(key)


@app.post("/api/models/{key}/sign")
def sign(key: str, body: Sign):
    desk.sign(_key(key), body.role, body.who)
    return desk.detail(key)


@app.post("/api/models/{key}/release")
def release(key: str, body: Who):
    desk.release(_key(key), body.who)
    return desk.detail(key)


@app.post("/api/models/{key}/rollback")
def rollback(key: str, body: Who):
    desk.rollback(_key(key), body.who)
    return desk.detail(key)


@app.post("/api/models/{key}/retire")
def retire(key: str, body: Who):
    desk.retire(_key(key), body.who)
    return desk.detail(key)


@app.get("/api/log")
def log():
    return desk.log


@app.post("/api/reset")
def reset():
    desk.reset()
    return desk.board()
