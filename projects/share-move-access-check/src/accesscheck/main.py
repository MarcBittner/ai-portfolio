import os
import threading
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as AnyHTTPException

from . import answer, script
from .acl import InputError
from .engine import Wave
from .people import short

app = FastAPI(title="Share move access check", docs_url=None, redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=2000)
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 9_000_000
# A large share needs about 60 MB while it is checked, so shares are checked one after the other.
_one = threading.Lock()
SAMPLE = Path(__file__).parent / "sample"
Text = Annotated[str, Field(max_length=1_000_000)]


class Inputs(BaseModel):
    icacls: Annotated[str, Field(max_length=4_000_000)]
    groups: Text
    people: Text
    shares: Text
    files: Text


class Check(BaseModel):
    inputs: Inputs
    mode: Literal["copy", "groups"] = "copy"
    decisions: dict[str, Literal["limit", "keep"]] = {}


class Explain(Check):
    folder: str
    login: str


class Ask(Check):
    login: str
    question: Annotated[str, Field(min_length=3, max_length=300)]


@app.exception_handler(RequestValidationError)
async def plain_error(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(p) for p in first["loc"] if p not in ("body", "inputs"))
    return JSONResponse({"detail": f"{where or 'The request'}: {first['msg']}"}, status_code=422)


@app.exception_handler(AnyHTTPException)
async def not_found(request: Request, e: AnyHTTPException):
    if e.status_code == 404 and not request.url.path.startswith("/api/"):
        return HTMLResponse('<!doctype html><html lang="en"><meta name="viewport" content="width=device-width"><title>No such page</title>'
                            '<p>There is no page at this address. <a href="/">Open the access check</a></p></html>', 404)
    return JSONResponse({"detail": e.detail}, e.status_code)


@app.exception_handler(InputError)
async def input_error(_: Request, e: InputError):
    return JSONResponse({"detail": str(e)}, status_code=422)


@app.middleware("http")
async def not_too_large(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or not 0 < int(size) <= MAX_BODY):
        return JSONResponse({"detail": "The share is too large for this page. Check it in parts."}, status_code=413)
    return await call_next(request)


def wave(c: Check) -> Wave:
    w = Wave(c.inputs.model_dump())
    w.decide(c.mode, c.decisions)
    return w


def person(w: Wave, login: str) -> str:
    if short(login) not in w.d.bit:
        raise HTTPException(422, f"{login[:60]} is not an active person in the people list.")
    return short(login)


@app.get("/health")
def health():
    return {"status": "ok", "model": "set" if os.environ.get("LLM_GATEWAY_URL") else "none"}


@lru_cache(maxsize=1)
def sample_inputs() -> dict[str, str]:
    return {f.stem: f.read_text(encoding="utf-8") for f in sorted(SAMPLE.iterdir()) if f.suffix in (".txt", ".csv")}


@app.get("/api/sample")
def sample():
    return sample_inputs()


@app.post("/api/check")
def check(c: Check):
    with _one:
        return wave(c).report(c.mode, c.decisions)


@app.post("/api/explain")
def explain(c: Explain):
    with _one:
        w = wave(c)
        unit = w.unit_of.get(c.folder.lower())
        if not unit:
            raise HTTPException(422, f"{c.folder[:80]} is not in the icacls output.")
        return w.explain(unit, person(w, c.login))


@app.post("/api/ask")
def ask(c: Ask):
    with _one:
        w = wave(c)
        login, names = person(w, c.login), [p.name for p in w.d.people]
        today, after = w.readable(login, "today"), w.readable(login, "after")
        del w
    # The same files give the same answer, so the model is asked once.
    same = [f.path for f in answer.find(c.question, today)] == [f.path for f in answer.find(c.question, after)]
    if same:
        first = answer.answer(c.question, today, names)
        return {"today": first, "after": first}
    # Both at once, so a model that does not reply is waited for once.
    with ThreadPoolExecutor(2) as pool:
        first, second = pool.map(lambda files: answer.answer(c.question, files, names), (today, after))
    return {"today": first, "after": second}


@app.post("/api/script")
def write_script(c: Check):
    with _one:
        w = wave(c)
        if c.mode != "groups" or w.blockers(c.mode, c.decisions):
            raise HTTPException(409, "The script is written only for a wave with nothing left to settle.")
        return {"text": script.write(w)}


if (WEB / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})
