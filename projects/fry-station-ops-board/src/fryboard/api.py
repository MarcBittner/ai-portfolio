import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, analytics, db, seed
from .messages import clock

app = FastAPI(title="Fry station operations")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))


class Batch(BaseModel):
    store_id: str
    messages: list = Field(max_length=2000)


def known(c, store_id: str) -> None:
    if not c.execute("SELECT 1 FROM stores WHERE id = %s", (store_id,)).fetchone():
        raise HTTPException(404, "No such store")


def send(store_id: str, messages: list, source: str) -> dict:
    with db.connect() as c:
        known(c, store_id)
        try:
            return db.ingest(c, store_id, messages, source)
        except OverflowError as ex:
            raise HTTPException(409, str(ex)) from ex


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1 FROM stores LIMIT 1")
    return {"status": "ok", "database": "postgresql"}


@app.get("/api/fleet")
def fleet() -> dict:
    with db.connect() as c:
        stores = analytics.fleet(c)
        pipeline = c.execute("SELECT sum(accepted)::int AS accepted, sum(duplicates)::int AS duplicates, "
                             "sum(rejected)::int AS rejected FROM batches").fetchone()
        rejects = c.execute("SELECT id, message_id, reason FROM rejects ORDER BY id DESC LIMIT 5").fetchall()
    return {"stores": stores, "pipeline": pipeline, "rejects": rejects,
            "shift": {"from": clock(0), "to": clock(480)}}


@app.get("/api/stores/{store_id}")
def store(store_id: str) -> dict:
    with db.connect() as c:
        d = analytics.detail(c, store_id)
    if not d:
        raise HTTPException(404, "No such store")
    return d


@app.post("/api/ingest")
def ingest(batch: Batch) -> dict:
    return send(batch.store_id, batch.messages, "API")


@app.post("/api/replay")
def replay() -> dict:
    return send(seed.OUTAGE_STORE, seed.buffered_batch(), "Buffered gateway upload")


@app.post("/api/stores/{store_id}/report")
def report(store_id: str, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return ai.report(store(store_id), visitor)


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return {"status": "reset"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
