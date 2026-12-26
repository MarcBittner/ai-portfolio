import inspect
import json
import os
import pprint
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field, StringConstraints

from . import connector_main, reading
from .columns import match
from .prove import prove
from .reading import Unreadable, run

HERE = Path(__file__).parent
MAX_BODY = 1_500_000
SITES = {"one": ("past", "sheets", "ingredients", "today", "after"), "two": ("past", "sheets", "ingredients", "today")}
app = FastAPI(title="Pharmacy connector dose proof", docs_url=None, redoc_url=None, openapi_url=None)

Text = Annotated[str, StringConstraints(max_length=400_000)]
Short = Annotated[str, StringConstraints(max_length=200)]
Columns = dict[Short, Short]
Basis = Literal["base", "salt"]
Reading = tuple[Literal[reading.UNIT], Literal[reading.STRENGTH], Literal[reading.QTY]]


class Files(BaseModel):
    past: Text
    sheets: Text


class Rules(BaseModel):
    unit: Literal[reading.UNIT] = "mg"
    strength: Literal[reading.STRENGTH] = "tablet"
    qty: Literal[reading.QTY] = "tablets"
    basis: dict[Short, Basis] = Field(default_factory=dict, max_length=100)


class ProveRequest(Files):
    ingredients: Text
    orders: Columns
    worksheet: Columns
    rules: Rules
    answers: dict[Short, Short] = Field(default_factory=dict, max_length=110)
    tolerance: float = Field(ge=0.5, le=10)
    aside: list[Short] = Field(default_factory=list, max_length=1000)


class Ingredient(BaseModel):
    name: Short
    words: list[Short] = Field(min_length=1, max_length=20)
    powder: Short
    factor: float = Field(ge=1, le=5)


class Config(BaseModel):
    columns: Columns
    reading: Reading
    standing: list[Reading] = Field(min_length=1, max_length=16)
    basis: dict[Short, list[Basis]] = Field(max_length=100)
    ingredients: list[Ingredient] = Field(min_length=1, max_length=100)
    strongest: dict[Short, Annotated[float, Field(gt=0, le=1e6)]] = Field(max_length=100)
    known: dict[Short, tuple[Annotated[float, Field(gt=0, le=1e9)], Annotated[int, Field(gt=0, le=10**9)]] | None] = Field(
        max_length=3000)


class RunRequest(BaseModel):
    export: Text
    config: Config


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > MAX_BODY:
            return JSONResponse({"error": "That is more text than this demo takes (1.5 MB)."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.exception_handler(Unreadable)
async def refused(_: Request, e: Unreadable):
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def malformed(_: Request, e: RequestValidationError):
    where = ".".join(str(x) for x in e.errors()[0]["loc"][1:])[:80]
    if where == "tolerance":
        return JSONResponse({"error": "The weighing error must be a number from 0.5 to 10 percent."}, 422)
    names = {"past": "past orders", "sheets": "worksheets", "ingredients": "ingredients", "export": "orders in today's export"}
    if e.errors()[0]["type"] == "string_too_long" and where in names:
        return JSONResponse({"error": f"The {names[where]} are longer than 400,000 characters."}, 422)
    return JSONResponse({"error": f"This part of the request cannot be used: {where or 'body'}."}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample/{site}")
def sample(site: Literal["one", "two"]):
    return {k: (HERE / "samples" / f"{site}-{k}.csv").read_text() for k in SITES[site]}


@app.post("/api/columns")
def columns(q: Files):
    return match(q.past, q.sheets)


@app.post("/api/prove")
def do_prove(q: ProveRequest):
    allowed = {"unit": reading.UNIT, "strength": reading.STRENGTH, "qty": reading.QTY}
    for k, v in q.answers.items():
        if v not in (("base", "salt") if k.startswith("basis:") else allowed.get(k, ())):
            raise Unreadable("One of the answers does not belong to a question.")
    return prove(q.past, q.sheets, q.ingredients, q.orders, q.worksheet, q.rules.model_dump(), q.answers, q.tolerance, q.aside)


@app.post("/api/run")
def do_run(q: RunRequest):
    return run(q.export, q.config.model_dump())


def connector_text(config: dict) -> str:
    """One file: the reading rules of this app, the proven settings, and the part that reads files."""
    shared = inspect.getsource(reading)
    _doc, _, code = shared.partition('"""\nimport csv\n')
    tail = inspect.getsource(connector_main).split("# --- copied from here ---\n", 1)[1]
    head = ('"""Pharmacy order connector. Reads one export, writes one print job per new order, prints nothing when the\n'
            'export changed its meaning. Python 3.11 or newer, no packages.\n\n'
            '    python connector.py export.csv outbox\n"""\n')
    settings = pprint.pformat(json.loads(json.dumps(config)), width=120, sort_dicts=False)
    return f"{head}import csv\nimport json\nimport os\nimport pathlib\nimport sys\n{code}\n\nCONFIG = {settings}\n{tail}"


@app.post("/api/connector")
def connector(q: Config):
    return PlainTextResponse(connector_text(q.model_dump()), headers={"content-disposition": 'attachment; filename="connector.py"'})


DIST = Path(os.environ.get("WEB_DIST", HERE.parent.parent / "web" / "dist"))


@app.get("/{path:path}")
def page(path: str):
    if path.startswith("api/"):
        return JSONResponse({"error": "There is no such address."}, 404)
    target = (DIST / path).resolve()
    if path and target.is_file() and target.is_relative_to(DIST.resolve()):
        return FileResponse(target, headers={"cache-control": "public, max-age=31536000, immutable"} if "/assets/" in f"/{path}" else {})
    if not (DIST / "index.html").is_file():
        return JSONResponse({"error": "The page is not built. Run npm run build in web."}, 404)
    return FileResponse(DIST / "index.html", headers={"cache-control": "no-cache"})
