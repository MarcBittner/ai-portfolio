"""HTTP layer. The page sends its earlier loads with each request; the server replays them and keeps nothing."""
import json
import os
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, StringConstraints

from . import ledger, model, parse, reading, search
from .sample import files

MAX_BODY = 4_000_000
app = FastAPI(title="Payout file mapping proof")
Name = Annotated[str, StringConstraints(max_length=80)]
Word = Annotated[str, StringConstraints(max_length=200)]
FieldName = Literal["id", "date", "currency", "amount", "type", "fee", "status", "reference", "merchant"]


class Reading(BaseModel):
    columns: dict[FieldName, Name]
    decimal: Literal[",", "."]
    date_order: Literal["ymd", "dmy", "mdy"]
    unit: Literal["major", "hundredth", "iso"]
    sign: Literal["written", "type"]
    fee: Literal["ignore", "subtract", "add"]
    rows: Literal["all", "settled"]
    repeats: Literal["keep", "reference"]
    types: Annotated[dict[Word, Literal["in", "out", "?"]], Field(max_length=60)] = {}
    statuses: Annotated[dict[Word, Literal["settled", "not", "?"]], Field(max_length=60)] = {}
    confirmed: bool = False


class File(BaseModel):
    name: Annotated[str, StringConstraints(min_length=1, max_length=120)]
    text: Annotated[str, StringConstraints(max_length=800_000)]
    advice: Annotated[str, StringConstraints(max_length=40_000)]


class Load(File):
    reading: Reading


class OpenIn(BaseModel):
    file: File
    last: Reading | None = None
    ask_model: bool = False


class Work(BaseModel):
    loads: Annotated[list[Load], Field(max_length=8)] = []
    file: File
    reading: Reading


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    e = exc.errors()[0]
    where = " ".join(str(x) for x in e["loc"] if x != "body")
    return JSONResponse({"detail": f"{where}: {e['msg']}".strip(": ")}, 422)


@app.exception_handler(ledger.Refused)
async def refused(_: Request, exc: ledger.Refused):
    return JSONResponse({"detail": str(exc)}, 409)


@app.exception_handler(ValueError)
async def bad_value(_: Request, exc: ValueError):
    return JSONResponse({"detail": str(exc)[:400]}, 422)


@app.middleware("http")
async def small_bodies_only(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request must state its length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is too much text at once. Keep all files under 4 MB."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


def known_columns(r: dict, table: dict) -> dict:
    lost = [c for c in r["columns"].values() if c not in table["header"]]
    if lost:
        raise ValueError(f"The file has no column {', '.join(lost)}.")
    if len(set(r["columns"].values())) < len(r["columns"]):
        raise ValueError("One column is used for two fields.")
    return r


def unpack(q: Work) -> tuple[list[dict], dict, dict]:
    loads = [x.model_dump() for x in q.loads]
    for x in [*loads, {**q.file.model_dump(), "reading": q.reading.model_dump()}]:
        known_columns(x["reading"], parse.table(x["text"]))
    return loads, q.file.model_dump(), q.reading.model_dump()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {"files": files(), "fields": reading.FIELDS, "required": reading.REQUIRED, "words": reading.WORDS}


@app.post("/api/open")
def open_file(q: OpenIn):
    table = parse.table(q.file.text)
    parse.advice(q.file.advice)
    if q.last and not q.ask_model:
        got = {"reading": reading.carry(q.last.model_dump(), table), "by": "last", "refused": [],
               "note": "The reading of the last loaded file is tried first."}
    elif q.ask_model:
        got = model.propose(table)
    else:
        got = {"reading": reading.propose(table), "by": "rules", "refused": [], "note": "The columns were matched by a word list."}
    return {**got, "header": table["header"], "sep": table["sep"], "sample": table["rows"][:8], "rows": len(table["rows"])}


@app.post("/api/words")
def words(q: Work):
    """The meanings of types and statuses after a column was changed by hand."""
    table = parse.table(q.file.text)
    r = known_columns(q.reading.model_dump(), table)
    return {**r, **reading.vocabulary(table, r["columns"], r)}


@app.post("/api/check")
def check(q: Work):
    return ledger.check(*unpack(q))


@app.post("/api/search")
def find(q: Work):
    return search.search(*unpack(q))


@app.post("/api/load")
def load(q: Work):
    loads, file, r = unpack(q)
    return ledger.load(loads, {**file, "reading": r})


@app.post("/api/contract")
def contract(q: Work):
    loads, file, r = unpack(q)
    c = ledger.check(loads, file, r)
    table = parse.table(file["text"])
    return {"text": json.dumps({
        "proven_with": file["name"], "state": c["state"], "totals_closed": f"{c['closed']} of {len(c['totals'])}", "separator": table["sep"],
        "columns_expected": table["header"], "reading": {k: v for k, v in r.items() if k != "confirmed"}, "confirmed_by_client": r["confirmed"],
        "in_words": c["says"],
        "stop_when": ["a column is missing or new words appear in type or status", "a row cannot be read exactly",
                      "a payout total does not match", "a loaded transaction comes back with another amount"]}, ensure_ascii=False, indent=2) + "\n"}


@app.api_route("/api/{rest:path}", methods=["GET", "POST"], include_in_schema=False)
def no_such(rest: str):
    return JSONResponse({"detail": "There is nothing at this address."}, 404)


DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))


@app.get("/{path:path}", include_in_schema=False)
def page(path: str):
    try:
        f = (DIST / path).resolve()
        found = bool(path) and f.is_relative_to(DIST.resolve()) and f.is_file()
    except (OSError, ValueError):  # a name too long for the disk, or one with a zero byte
        return JSONResponse({"detail": "There is nothing at this address."}, 404, headers={"cache-control": "private, no-store"})
    if found:
        long = path.startswith("assets/")
        return FileResponse(f, headers={"cache-control": "public, max-age=31536000, immutable" if long else "no-cache"})
    if "." in path.rsplit("/", 1)[-1]:
        return JSONResponse({"detail": "There is no such file."}, 404, headers={"cache-control": "private, no-store"})
    index = DIST / "index.html"
    if not index.is_file():
        return JSONResponse({"detail": "The page is not built. Run npm run build in web."}, 404)
    return FileResponse(index, headers={"cache-control": "no-cache"})
