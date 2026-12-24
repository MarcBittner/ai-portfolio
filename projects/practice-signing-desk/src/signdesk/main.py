"""HTTP side. The browser holds the practice and sends it with each request; the server keeps nothing."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from . import model
from .advice import advise, alternatives
from .note import write_note
from .planner import recommend
from .practice import Practice
from .sample import sample_practice

app = FastAPI(title="Practice signing desk")
STATIC = Path(__file__).parent / "static"
MAX_BODY = 40_000


@app.middleware("http")
async def small_bodies_only(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY or "transfer-encoding" in request.headers):
        return JSONResponse({"error": "The practice is too large for this page."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    said = first["msg"].removeprefix("Value error, ").replace("Input should be", "must be")
    if first["type"] == "string_too_short":
        said = "write a name"
    elif first["type"] in ("int_from_float", "int_parsing"):
        said = "must be a whole number"
    at, body = first["loc"], e.body if isinstance(e.body, dict) else {}
    if len(at) > 3 and isinstance(at[2], int):
        name = str(body[at[1]][at[2]].get("name", ""))[:80]
        name = name if name.strip() and name.isprintable() else f"{at[1]} {at[2] + 1}"
        field = {"earliest": "earliest start", "latest": "latest start"}.get(at[3], str(at[3]).replace("_", " "))
        return JSONResponse({"error": f"{name}, {field}: {said}."}, 422)
    # These sentences already begin with the name of the entry.
    parts = [] if first["type"] == "value_error" and len(at) == 3 else at[1:]
    where = " ".join(str(x + 1) if isinstance(x, int) else str(x).replace("_", " ") for x in parts)
    return JSONResponse({"error": f"{where}: {said}." if where else f"{said[:1].upper()}{said[1:]}."}, 422)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html", headers={"cache-control": "no-cache"})


@app.get("/app.js")
def script() -> FileResponse:
    return FileResponse(STATIC / "app.js", media_type="text/javascript", headers={"cache-control": "no-cache"})


@app.get("/api/sample")
def sample() -> dict:
    return {"practice": sample_practice(), "model": model.configured()}


@app.post("/api/advise")
def get_advice(p: Practice) -> dict:
    return advise(p)


@app.post("/api/alternatives")
def get_alternatives(p: Practice) -> dict:
    return alternatives(p)


@app.post("/api/note")
def get_note(p: Practice, x_visitor: str = Header(default="", max_length=64)):
    if recommend(p) is None:
        return JSONResponse({"error": "Signed work does not fit right now. Choose a repair first, then write the note."}, 409)
    return write_note(p, model.gateway if model.configured() else None, x_visitor)
