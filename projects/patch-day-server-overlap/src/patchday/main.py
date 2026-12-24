from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import plan
from .files import NAMES, PlanError

HERE = Path(__file__).parent
MAX_BODY = 300_000

app = FastAPI(title="Patch day server overlap", redoc_url=None)


class Files(BaseModel):
    release: str
    fleets: str
    cluster: str

    def files(self):
        return {k: getattr(self, k).replace("\r\n", "\n") for k in NAMES}


class Change(Files):
    fix: str = Field(max_length=40)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"error": "The request must state its length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"error": "The three files together are too large. The limit is 60,000 characters each."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
    if request.url.path != "/docs":
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(PlanError)
def explained(_, e):
    return JSONResponse({"error": str(e)}, 422)


# The readers walk files that people paste, so an odd shape is the file's fault and not the server's.
@app.exception_handler(TypeError)
@app.exception_handler(AttributeError)
@app.exception_handler(KeyError)
@app.exception_handler(ValueError)
@app.exception_handler(OverflowError)
def odd_shape(_, e):
    return JSONResponse({"error": "One of the files has a field in a shape that is not expected here. Compare it with the sample, "
                                  "or press Reset sample data."}, 422)


@app.exception_handler(404)
def not_found(request, _):
    if request.method == "GET" and not request.url.path.startswith(("/api/", "/static/")):
        return RedirectResponse("/")
    return JSONResponse({"error": "There is nothing at this address."}, 404)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    files = {k: (HERE / "sample" / n).read_text() for k, n in NAMES.items()}
    return {"files": files, "report": plan.report(files)}


@app.post("/api/check")
def check(body: Files):
    files = body.files()
    return {"files": files, "report": plan.report(files)}


@app.post("/api/change")
def change(body: Change):
    return plan.apply(body.files(), body.fix)


@app.post("/api/run-sheet")
def sheet(body: Files):
    return plan.run_sheet(body.files())


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
