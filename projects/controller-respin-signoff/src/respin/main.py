from functools import cache
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException

from . import plan
from .files import NAMES, FileError

HERE = Path(__file__).parent
MAX_BODY = 1_500_000
# The largest release needs about 100 MB for a few seconds, so two at once would not fit in the container.
ONE_AT_A_TIME = Lock()

app = FastAPI(title="Controller respin sign-off", redoc_url=None)


class Files(BaseModel):
    release: str
    cases: str
    results: str
    issues: str

    def files(self):
        return {k: getattr(self, k).replace("\r\n", "\n") for k in NAMES}


class Change(Files):
    fix: str = Field(max_length=200)


class Result(Files):
    case: str = Field(max_length=200)
    config: str = Field(max_length=200)
    status: str = Field(max_length=10)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"error": "The request must state its length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"error": "The four files together are too large. The limit is 200,000 characters each."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
    if request.url.path != "/docs":
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(FileError)
def explained(_, e):
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(RequestValidationError)
def incomplete(_, e):
    return JSONResponse({"error": f"The request is not complete: {e.errors()[0]['loc'][-1]}."}, 422)


# The readers walk files that people paste, so an odd shape is the file's fault and not the server's.
@app.exception_handler(TypeError)
@app.exception_handler(AttributeError)
@app.exception_handler(KeyError)
@app.exception_handler(ValueError)
@app.exception_handler(OverflowError)
def odd_shape(_, e):
    return JSONResponse({"error": "One of the files has a field in a shape that is not expected here. Compare it with the sample, "
                                  "or press Reset sample data."}, 422)


@app.exception_handler(HTTPException)
def lost(request: Request, e):
    if e.status_code == 404 and request.method == "GET" and not request.url.path.startswith(("/api/", "/static/")):
        return RedirectResponse("/")
    return JSONResponse({"error": "There is nothing at this address."}, e.status_code)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
@cache
def sample():
    files = {k: (HERE / "sample" / n).read_text() for k, n in NAMES.items()}
    return {"files": files, "report": plan.report(files)}


@app.post("/api/check")
def check(body: Files):
    files = body.files()
    with ONE_AT_A_TIME:
        return {"files": files, "report": plan.report(files)}


@app.post("/api/change")
def change(body: Change):
    with ONE_AT_A_TIME:
        return plan.change(body.files(), body.fix)


@app.post("/api/record")
def record(body: Result):
    with ONE_AT_A_TIME:
        return plan.record(body.files(), body.case, body.config, body.status)


@app.post("/api/play")
def play(body: Files):
    with ONE_AT_A_TIME:
        return plan.play(body.files())


@app.post("/api/post")
def post(body: Files):
    with ONE_AT_A_TIME:
        return plan.post(body.files())


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
