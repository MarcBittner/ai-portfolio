from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import db, service

PAGE = Path(__file__).parent / "static" / "index.html"


@asynccontextmanager
async def lifespan(_app):
    db.create_schema()
    yield


app = FastAPI(title="Carrier delivery bench", lifespan=lifespan)


@app.exception_handler(service.Missing)
def missing(_request: Request, exc: service.Missing):
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.exception_handler(service.Refused)
def refused(_request: Request, exc: service.Refused):
    return JSONResponse({"detail": str(exc)}, status_code=409)


class Note(BaseModel):
    note: str = Field(min_length=1, max_length=1500, pattern=r"^[^\x00]*$")


class Answer(BaseModel):
    answer: str | None = Field(default=None, max_length=80)


class Lever(BaseModel):
    move_product: bool = False


class Automate(BaseModel):
    automated: bool


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    with db.transaction() as cur:
        cur.execute("SELECT 1")
    return {"ok": True}


@app.get("/api/board")
def get_board():
    with db.transaction() as cur:
        return service.board(cur)


@app.get("/api/requests")
def get_requests():
    with db.transaction() as cur:
        return service.requests(cur)


@app.get("/api/requests/{request_id}")
def get_request(request_id: int):
    with db.transaction() as cur:
        return service.request(cur, request_id)


@app.post("/api/requests/{request_id}/draft")
def post_draft(request_id: int, body: Note):
    with db.transaction(write=True) as cur:
        service.redraft(cur, request_id, body.note)
        return service.request(cur, request_id)


@app.post("/api/requirements/{requirement_id}/answer")
def post_answer(requirement_id: int, body: Answer):
    with db.transaction(write=True) as cur:
        service.answer(cur, requirement_id, body.answer)
    return {"ok": True}


@app.post("/api/requests/{request_id}/plan")
def post_plan(request_id: int, body: Lever):
    with db.transaction() as cur:
        return service.build_plan(cur, request_id, body.move_product)


@app.post("/api/requests/{request_id}/commit")
def post_commit(request_id: int, body: Lever):
    with db.transaction(write=True) as cur:
        return service.commit(cur, request_id, body.move_product)


@app.delete("/api/requests/{request_id}/commit")
def delete_commit(request_id: int):
    with db.transaction(write=True) as cur:
        service.uncommit(cur, request_id)
    return {"ok": True}


@app.get("/api/requests/{request_id}/scope", response_class=PlainTextResponse)
def get_scope(request_id: int):
    with db.transaction() as cur:
        return service.scope_draft(cur, request_id)


@app.get("/api/bottlenecks")
def get_bottlenecks():
    with db.transaction() as cur:
        return service.bottlenecks(cur)


@app.post("/api/steps/{code}")
def post_step(code: str, body: Automate):
    with db.transaction(write=True) as cur:
        service.set_automated(cur, code, body.automated)
    return {"ok": True}


@app.post("/api/reset")
def post_reset():
    db.reset()
    return {"ok": True}
