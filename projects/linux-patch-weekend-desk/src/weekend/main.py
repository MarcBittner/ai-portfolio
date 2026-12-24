from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from . import desk
from .parse import InputError

STATIC = Path(__file__).parent / "static"
MAX_BODY = 6_000_000
Text = Annotated[str, StringConstraints(max_length=4_000_000)]


class Question(BaseModel):
    evidence: Text = ""
    inventory: Text = ""
    advisories: Text = ""
    repository: Text = ""
    scan: Text = ""
    jobs: Text = ""
    today: str
    start: str
    next: str
    hours: float = Field(ge=1, le=72)
    decisions: dict[str, str] = {}
    after: list[Text] = Field(default=[], max_length=20)


app = FastAPI(title="Linux patch weekend desk")


@app.middleware("http")
async def guard(request: Request, call_next):
    size = request.headers.get("content-length", "")
    if size.isdigit() and int(size) > MAX_BODY:
        return JSONResponse({"detail": "That is more than 6 MB of text. Split the fleet."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store" if request.url.path.startswith("/api") else "no-cache"
    return response


@app.exception_handler(InputError)
async def bad_input(_: Request, e: InputError):
    return JSONResponse({"detail": str(e)}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return desk.sample()


@app.post("/api/plan")
def plan(q: Question):
    return desk.answer(q.model_dump())


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/", StaticFiles(directory=STATIC))
