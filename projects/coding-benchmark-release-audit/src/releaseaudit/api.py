import json
from pathlib import Path
from threading import RLock

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import reader
from .audit import Audit, Refused, Unknown

app = FastAPI(title="Coding benchmark release audit")
STATIC = Path(__file__).with_name("static")
audit, lock = Audit(), RLock()


class Change(BaseModel):
    change: str = Field(max_length=100)


class Read(BaseModel):
    test: str = Field(max_length=100)


@app.middleware("http")
async def cache_rules(request: Request, call_next) -> Response:
    response = await call_next(request)
    shared = request.url.path == "/" or request.url.path.startswith("/static/")
    response.headers["cache-control"] = "no-cache" if shared else "private, no-store"
    return response


@app.exception_handler(Refused)
def refused(_: Request, error: Refused) -> JSONResponse:
    return JSONResponse({"detail": str(error), "blockers": error.blockers}, 409)


def known_task(task_id: str) -> dict:
    try:
        return audit.task(task_id)
    except Unknown as error:
        raise HTTPException(404, str(error)) from error


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/board")
def board() -> dict:
    with lock:
        return audit.board()


@app.get("/api/tasks/{task_id}")
def task(task_id: str) -> dict:
    with lock:
        return known_task(task_id)


@app.post("/api/tasks/{task_id}/change")
def change(task_id: str, body: Change) -> dict:
    with lock:
        known_task(task_id)
        try:
            return audit.apply(task_id, body.change)
        except Unknown as error:
            raise HTTPException(422, str(error)) from error


@app.post("/api/tasks/{task_id}/undo")
def undo(task_id: str) -> dict:
    with lock:
        known_task(task_id)
        audit.undo(task_id)
        return {"message": "Undone. The task is graded as it was first run."}


@app.post("/api/tasks/{task_id}/read")
def read(task_id: str, body: Read, request: Request) -> dict:
    with lock:
        t = known_task(task_id)
    if body.test not in t["tests"]:
        raise HTTPException(422, "No such test")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0]
    return reader.read(t["issue"], t["tests"][body.test], visitor)


@app.post("/api/publish")
def publish() -> dict:
    with lock:
        return audit.publish()


@app.post("/api/reopen")
def reopen() -> dict:
    with lock:
        audit.reopen()
        return audit.board()


@app.post("/api/reset")
def reset() -> dict:
    with lock:
        audit.reset()
        return audit.board()


@app.get("/api/release")
def release() -> Response:
    with lock:
        if not audit.released:
            raise Refused("Nothing is published yet.")
        body = json.dumps(audit.released, indent=2)
    return Response(body, media_type="application/json",
                    headers={"content-disposition": 'attachment; filename="release-notes.json"'})


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
