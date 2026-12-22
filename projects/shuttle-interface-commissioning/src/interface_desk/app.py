from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from . import db
from .pipeline import CHANGES, interface_document, run_test

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app):
    db.init()
    yield


app = FastAPI(title="Shuttle interface commissioning desk", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    with db.connect() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/api/state")
def state():
    with db.connect() as conn:
        return db.state(conn)


@app.post("/api/tests/run")
def run_all():
    with db.connect() as conn:
        settings, changes = db.settings(conn), db.applied(conn)
        for test in db.state(conn)["tests"]:
            db.save_result(conn, run_test(test["id"], settings), changes)
        return db.state(conn)


@app.post("/api/changes/{change_id}/apply")
def apply(change_id: str):
    if change_id not in CHANGES:
        raise HTTPException(404, "Unknown change request")
    with db.connect() as conn:
        db.apply_change(conn, change_id)
        return db.state(conn)


@app.post("/api/reset")
def reset():
    db.reset()
    with db.connect() as conn:
        return db.state(conn)


@app.get("/api/interface-document", response_class=PlainTextResponse)
def document():
    with db.connect() as conn:
        return interface_document(db.settings(conn))
