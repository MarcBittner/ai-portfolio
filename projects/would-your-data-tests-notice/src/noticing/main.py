import asyncio
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import own
from .checks import KINDS, Wrong
from .programs import PROGRAMS, TODAY
from .review import add_planned, built, files, review

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
MAX_BODY = 700_000


def _warm() -> None:
    for p in PROGRAMS:
        built(p.id)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # The warehouses take a few seconds to build. The health answer must not wait for them.
    threading.Thread(target=_warm, daemon=True).start()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
own_turn = asyncio.Semaphore(1)


class Given(BaseModel):
    files: dict[str, str] = Field(default_factory=dict)
    tolerance: float = 1
    hours: float = 2


class Add(Given):
    program: str | None = None


class Table(BaseModel):
    csv: str
    tests: str = ""
    figure: str | None = None
    group: str | None = None
    tolerance: float = 1


@app.middleware("http")
async def limits(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or "content-length" not in request.headers or int(size) > MAX_BODY):
        return JSONResponse({"problem": "The data is larger than 700 kB."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store" if request.url.path.startswith("/api/") else "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(Wrong)
async def wrong(_: Request, e: Wrong):
    return JSONResponse({"problem": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def unreadable(_: Request, e: RequestValidationError):
    where = next((str(x["loc"][-1]) for x in e.errors() if x.get("loc")), "")
    return JSONResponse({"problem": f"The request could not be read{f' at {where}' if where else ''}."}, 422)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/programs")
async def programs():
    return {"today": TODAY.isoformat(), "files": files(), "sql": {p.id: {m + ".sql": p.text(m + ".sql") for m in p.models} for p in PROGRAMS},
            "kinds": [{"kind": k, "arguments": [*need, *may], "minutes": m} for k, (_, need, may, m) in KINDS.items()]}


@app.post("/api/review")
async def do_review(g: Given):
    return await run_in_threadpool(review, g.files, g.tolerance, g.hours)


@app.post("/api/add")
async def do_add(g: Add):
    return {"files": await run_in_threadpool(add_planned, g.files, g.tolerance, g.hours, g.program)}


@app.post("/api/table")
async def do_table(t: Table):
    async with own_turn:
        return await run_in_threadpool(own.review, t.csv, t.tests, t.figure, t.group, t.tolerance)


@app.api_route("/{path:path}", methods=["GET", "HEAD"])
async def page(path: str):
    file = (WEB / (path or "index.html")).resolve()
    if file.is_relative_to(WEB.resolve()) and file.is_file():
        return FileResponse(file)
    return JSONResponse({"problem": "There is nothing at this address."}, 404)
