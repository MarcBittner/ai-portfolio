import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException

from .report import BadInput, Unsigned, analyze, sign

HERE = Path(__file__).parent
WEB = Path(os.environ.get("WEB_DIST", HERE.parents[1] / "web/dist"))
MAX_BYTES = 2_500_000

RUNS = [("run1", "Run 1", "9 March, first try"), ("run2", "Run 2", "11 March, after the fixes"),
        ("run3", "Run 3", "11 March, after the second reboot")]

app = FastAPI(title="GPU storage path sign-off")


class Ask(BaseModel):
    design: str = Field(max_length=20_000)
    capture: str = Field(max_length=2_000_000)
    promise: float | None = Field(default=None, gt=0, le=1000, allow_inf_nan=False)
    assume: list[str] = Field(default=[], max_length=200)


def sentence(status, text):
    return JSONResponse({"detail": text}, status_code=status, headers={"Cache-Control": "no-store"})


@app.middleware("http")
async def limit(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return sentence(411, "The request does not say how long it is.")
        if int(size) > MAX_BYTES:
            return sentence(413, "The capture is over 2 MB. Send one node at a time.")
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_, e):
    first = e.errors()[0]
    field = str(first["loc"][-1])
    if field == "promise":
        return sentence(422, "The promise must be a number above 0 and at most 1000 GB/s per GPU.")
    if first["type"] == "string_too_long":
        return sentence(422, f"The {field[:40]} is too long. The limit is {first['ctx']['max_length']:,} characters.")
    return sentence(422, f"The field \"{field[:40]}\" is missing or not text.")


@app.exception_handler(BadInput)
async def bad_input(_, e):
    return sentence(422, str(e))


@app.exception_handler(Unsigned)
async def unsigned(_, e):
    return sentence(409, str(e))


@app.exception_handler(HTTPException)
async def lost(request, e):
    if e.status_code != 404 or request.url.path.startswith("/api/"):
        return sentence(e.status_code, str(e.detail))
    return HTMLResponse('<!doctype html><html lang="en"><meta name="viewport" content="width=device-width"><title>Not found</title>'
                        '<body style="font:18px system-ui;margin:2em"><h1>There is no page here</h1>'
                        '<p><a href="/">Open the GPU storage path sign-off</a></p>', status_code=404)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/samples")
def samples():
    return {"design": (HERE / "samples/design.yaml").read_text(), "collector": (HERE / "collect.sh").read_text(),
            "runs": [{"key": k, "name": n, "note": note, "capture": (HERE / f"samples/{k}.txt").read_text()} for k, n, note in RUNS]}


@app.post("/api/analyze")
def api_analyze(ask: Ask):
    return analyze(ask.design, ask.capture, ask.promise, ask.assume)


@app.post("/api/sign")
def api_sign(ask: Ask):
    return sign(ask.design, ask.capture, ask.promise)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
