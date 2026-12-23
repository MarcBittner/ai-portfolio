from pathlib import Path
from threading import Lock

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel

from . import bundle, engine

app = FastAPI(title="Lakehouse domain cutover desk")
desk = engine.Desk()
lock = Lock()
STATIC = Path(__file__).parent / "static"


class Key(BaseModel):
    key: str


class Classification(BaseModel):
    column: str
    classification: str


@app.exception_handler(engine.Refused)
def refused(_, exc):
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    with lock:
        return desk.state()


@app.post("/api/reset")
def reset():
    with lock:
        desk.reset()
        return desk.state()


@app.post("/api/run")
def run():
    with lock:
        desk.run()
        return desk.state()


@app.post("/api/accept")
def accept(body: Key):
    with lock:
        desk.accept(body.key)
        return desk.state()


@app.post("/api/classify")
def classify(body: Classification):
    with lock:
        desk.classify(body.column, body.classification)
        return desk.state()


@app.post("/api/approve")
def approve():
    with lock:
        desk.approve()
        return desk.state()


@app.get("/api/view/{principal}")
def view(principal: str):
    with lock:
        return engine.view(desk.db, desk.classes, principal)


@app.get("/api/bundle")
def bundle_files():
    with lock:
        return {"approved": desk.approved, "files": bundle.files(desk.classes)}


@app.get("/api/bundle/{path:path}", response_class=PlainTextResponse)
def bundle_file(path: str):
    with lock:
        found = bundle.files(desk.classes).get(path)
    return PlainTextResponse(found or "No such file", status_code=200 if found else 404)
