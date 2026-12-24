import json
import threading
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException

from .advisories import merge, read
from .models import Week
from .planner import make_plan, message, suggest

HERE = Path(__file__).parent
SAMPLE_ADVISORIES = (HERE / "advisories.txt").read_text()
NEW_ADVISORIES = (HERE / "new_advisories.txt").read_text()
MAX_BODY = 400_000
app = FastAPI(title="Change night cover planner")
slots = threading.Semaphore(2)


def sample_week() -> Week:
    return Week(**json.loads((HERE / "sample.json").read_text()))


class AdvisoriesIn(BaseModel):
    week: Week
    text: Annotated[str, Field(max_length=200_000)]


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size, chunks = 0, []
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_BODY:
                return JSONResponse({"detail": "That is too much text at once."}, 413)
            chunks.append(chunk)
        request._body = b"".join(chunks)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store" if request.url.path.startswith("/api/") else "no-cache"
    return response


@app.exception_handler(RequestValidationError)
async def unreadable(_, exc: RequestValidationError):
    e = exc.errors()[0]
    where = [str(x).replace("_", " ") for x in e["loc"] if isinstance(x, str) and x not in ("body", "week")]
    return JSONResponse({"detail": f"Check {where[-1] if where else 'the input'}: {e['msg'].removeprefix('Value error, ')}."}, 422)


@app.exception_handler(HTTPException)
async def nothing_here(request: Request, exc: HTTPException):
    if exc.status_code == 404 and request.method == "GET" and not request.url.path.startswith("/api/"):
        return RedirectResponse("/")
    return JSONResponse({"detail": str(exc.detail)}, exc.status_code)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {"week": sample_week(), "advisories": NEW_ADVISORIES}


@app.post("/api/plan")
def plan(w: Week):
    with slots:
        p = make_plan(w)
        return {"plan": p, "moves": suggest(w), "message": message(w, p)}


@app.post("/api/advisories")
def advisories(x: AdvisoriesIn):
    found = read(x.text)
    if not found:
        return JSONResponse({"detail": "No security advisory found. Paste the output of: dnf updateinfo info --security"}, 422)
    after, rest = merge(x.week, found)
    return {"week": after, "found": len(found), "rest": rest,
            "changed": after.model_dump() != x.week.model_dump()}


@app.get("/")
def page():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/", StaticFiles(directory=HERE / "static"))
