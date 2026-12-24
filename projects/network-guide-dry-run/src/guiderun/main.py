import difflib
import re
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator

from .host import Machine
from .sample import AUTHOR, READER, SAMPLES
from .walk import analyse

STATIC = Path(__file__).parent / "static"
MAX_BODY = 200_000

app = FastAPI(title="Network guide dry run")


class MachineIn(BaseModel):
    uplink: str
    private: str
    private_up: bool
    console: bool

    @field_validator("uplink", "private")
    @classmethod
    def a_name_linux_accepts(cls, v):
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.-]{0,14}", v) or v == "lo":
            raise ValueError("an interface name has 1 to 15 letters, digits, dots or hyphens and starts with a letter")
        return v

    @model_validator(mode="after")
    def two_names(self):
        if self.uplink == self.private:
            raise ValueError("the two interfaces need different names")
        return self


class RunIn(BaseModel):
    guide: str = Field(max_length=60_000)
    original: str = Field(default="", max_length=60_000)
    reader: MachineIn
    author: MachineIn


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"error": "This request does not say how long it is."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"error": "This guide is too long. The limit is 60,000 characters."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache" if request.url.path.startswith("/static") else "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def bad_request(_, e):
    first = e.errors()[0]
    if first["type"] == "string_too_long":
        text = "This guide is too long. The limit is 60,000 characters."
    elif first["type"] == "value_error":
        text = str(first["ctx"]["error"])
        text = text[0].upper() + text[1:] + "."
    else:
        text = f"Something is missing or not readable here: {'.'.join(str(x) for x in first['loc'][1:]) or 'the request'}."
    return JSONResponse({"error": text}, 422)


@app.exception_handler(404)
async def not_found(request: Request, _):
    if "text/html" not in request.headers.get("accept", ""):
        return JSONResponse({"error": "There is nothing at this address."}, 404)
    return HTMLResponse("<!doctype html><html lang=en><meta name=viewport content='width=device-width'><title>Page not found</title>"
                        "<link rel=stylesheet href=/static/style.css><main><h1>There is no page at this address</h1>"
                        "<p><a href=\"/\">Open the network guide dry run</a></p></main></html>", 404)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/samples")
def samples():
    machines = {k: {x: y for x, y in m.items() if x != "name"} for k, m in (("reader", READER), ("author", AUTHOR))}
    return {"samples": SAMPLES, **machines}


@app.post("/api/run")
def run(body: RunIn):
    text, original = (x.replace("\r\n", "\n") for x in (body.guide, body.original))
    out = analyse(text, Machine("Reader", **body.reader.model_dump()), Machine("Author", **body.author.model_dump()))
    diff = difflib.unified_diff(original.split("\n"), text.split("\n"), "guide.md", "guide.md", lineterm="", n=1)
    return {**out, "guide": text, "diff": list(diff) if original else []}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
