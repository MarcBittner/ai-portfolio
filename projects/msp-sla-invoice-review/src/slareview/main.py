import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .review import Request as ReviewRequest
from .review import Unreadable, run, sample

MAX_BODY = 4_000_000
app = FastAPI(title="MSP SLA and invoice review")


def refused(status: int, message: str) -> JSONResponse:
    return JSONResponse({"errors": [{"file": "", "line": 0, "message": message}], "more": 0}, status)


@app.middleware("http")
async def size_limit(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return refused(411, "The request needs a content length.")
        if int(length) > MAX_BODY:
            return refused(413, "The files are over 4 MB in total. Export one month at a time.")
    return await call_next(request)


@app.exception_handler(Unreadable)
async def unreadable(_, e: Unreadable):
    return JSONResponse({"errors": e.errors, "more": e.more}, 422)


@app.exception_handler(RequestValidationError)
async def malformed(_, e: RequestValidationError):
    first = e.errors()[0]
    return refused(422, f"{'.'.join(str(p) for p in first['loc'][1:])}: {first['msg']}")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def get_sample():
    return sample()


@app.post("/api/review")
def post_review(req: ReviewRequest):
    return run(req)


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
