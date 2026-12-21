from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .board import Board, RuleError

app = FastAPI(title="squad-change-board")
STATIC = Path(__file__).parent / "static"
board = Board()


class ItemIn(BaseModel):
    kind: str
    title: str = Field(min_length=3, max_length=120)
    target: str = Field(min_length=2, max_length=40, pattern=r"^[a-z0-9_-]+$")
    points: int = Field(ge=1, le=13)


class MoveIn(BaseModel):
    to: str


class TestIn(BaseModel):
    name: str = Field(min_length=3, max_length=80)


@app.exception_handler(RuleError)
async def rule_error(_, exc: RuleError):
    return JSONResponse({"error": exc.message, "blockers": exc.blockers}, status_code=409)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state():
    return board.snapshot()


@app.post("/api/items")
def add_item(body: ItemIn):
    board.add(body.kind, body.title, body.target, body.points)
    return board.snapshot()


@app.post("/api/items/{item_id}/move")
def move(item_id: int, body: MoveIn):
    board.move(item_id, body.to)
    return board.snapshot()


@app.post("/api/items/{item_id}/tests")
def add_test(item_id: int, body: TestIn):
    board.add_test(item_id, body.name)
    return board.snapshot()


@app.post("/api/next-day")
def next_day():
    board.next_day()
    return board.snapshot()


@app.post("/api/reset")
def reset():
    global board
    board = Board()
    return board.snapshot()


if STATIC.exists():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")
