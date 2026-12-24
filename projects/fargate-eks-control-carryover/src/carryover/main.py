from functools import lru_cache
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException

from . import fixes, record
from .controls import assess
from .parse import InputError

HERE = Path(__file__).parent
MAX_BODY = 400_000
ONE_AT_A_TIME = Lock()  # a large file needs memory while it is read, and visitors share the server

app = FastAPI(title="Fargate to EKS control carryover", docs_url="/docs", redoc_url=None)


class Files(BaseModel):
    task: str
    tf: str
    k8s: str
    workload: str | None = Field(default=None, max_length=253)

    def files(self):
        return {"task": self.task.replace("\r\n", "\n"), "tf": self.tf.replace("\r\n", "\n"), "k8s": self.k8s.replace("\r\n", "\n")}


class FixRequest(Files):
    fix: str = Field(max_length=40)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"error": "The request must state its length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"error": "The three files together are too large. The limit is 80,000 characters each."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:" if request.url.path != "/docs" else ""
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(HTTPException)
def wrong_address(request, e):
    if e.status_code == 404 and request.method == "GET" and not request.url.path.startswith(("/api/", "/static/")):
        return RedirectResponse("/")
    return JSONResponse({"error": str(e.detail)}, e.status_code)


@app.exception_handler(InputError)
def bad_input(_, e):
    return JSONResponse({"error": str(e)}, 422)


# The checks walk files that people paste, so an odd shape is the reader's file and not a server fault.
@app.exception_handler(TypeError)
@app.exception_handler(AttributeError)
@app.exception_handler(KeyError)
@app.exception_handler(ValueError)
def odd_shape(_, e):
    return JSONResponse({"error": "One of the files has a field in a shape this check does not expect. Compare it with the "
                                  "sample, or press Reset sample data."}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
@lru_cache
def sample():
    names = {"task": "task-definition.json", "tf": "platform.tf", "k8s": "manifests.yaml"}
    f = {k: (HERE / "sample" / n).read_text() for k, n in names.items()}
    return {"files": f, "report": assess(f["task"], f["tf"], f["k8s"]), "fixes": {k: v[0] for k, v in fixes.FIXES.items()}}


@app.post("/api/assess")
def do_assess(body: Files):
    f = body.files()
    with ONE_AT_A_TIME:
        return {"files": f, "report": assess(f["task"], f["tf"], f["k8s"], body.workload)}


@app.post("/api/fix")
def do_fix(body: FixRequest):
    with ONE_AT_A_TIME:
        if body.fix == "rest":
            return fixes.apply_rest(body.files(), body.workload)
        return fixes.apply(body.files(), body.fix, body.workload)


@app.post("/api/record")
def do_record(body: Files):
    with ONE_AT_A_TIME:
        return record.write(body.files(), body.workload)


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
