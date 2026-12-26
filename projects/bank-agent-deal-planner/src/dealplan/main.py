"""Serves the page and words the replies. Plans are worked out in the browser; the server stores nothing."""
import os
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, StringConstraints

from . import reply

MAX_BODY = 40_000
app = FastAPI(title="Bank agent deal planner")
Line = Annotated[str, StringConstraints(min_length=1, max_length=600)]


class Facts(BaseModel):
    deal: Annotated[str, StringConstraints(min_length=1, max_length=80)]
    region: Annotated[str, StringConstraints(max_length=60)]
    decision: Literal["in", "out", "redraw", "date", "late", "nolift"]
    when: Annotated[str, StringConstraints(max_length=900)] = ""
    reasons: Annotated[list[Line], Field(min_length=1, max_length=8)]
    ways: Annotated[list[Line], Field(max_length=5)] = []


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    e = exc.errors()[0]
    where = " ".join(str(x) for x in e["loc"] if x != "body")
    return JSONResponse({"detail": f"{where}: {e['msg']}".strip(": ")}, 422)


@app.middleware("http")
async def small_bodies_only(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request must state its length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is too much text at once."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/reply")
def make_reply(facts: Facts):
    return reply.write(facts.model_dump())


@app.api_route("/api/{rest:path}", methods=["GET", "POST"], include_in_schema=False)
def no_such(rest: str):
    return JSONResponse({"detail": "There is nothing at this address."}, 404)


DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))


@app.get("/{path:path}", include_in_schema=False)
def page(path: str):
    try:
        f = (DIST / path).resolve()
        found = bool(path) and f.is_relative_to(DIST.resolve()) and f.is_file()
    except (OSError, ValueError):  # a name too long or with a zero byte
        return JSONResponse({"detail": "There is no such page."}, 404)
    if found:
        long = path.startswith("assets/")
        return FileResponse(f, headers={"cache-control": "public, max-age=31536000, immutable" if long else "no-cache"})
    if "." in path.rsplit("/", 1)[-1]:
        return JSONResponse({"detail": "There is no such file."}, 404, headers={"cache-control": "private, no-store"})
    index = DIST / "index.html"
    if not index.is_file():
        return JSONResponse({"detail": "The page is not built. Run npm run build in web."}, 404)
    return FileResponse(index, headers={"cache-control": "no-cache"})
