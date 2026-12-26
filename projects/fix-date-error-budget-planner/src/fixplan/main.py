import csv
import io
import os
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from . import notes, options, sample
from .model import Change, Week
from .plan import report

app = FastAPI(title="Fix dates against the error budget")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 200_000
COLUMNS = ["id", "client", "title", "rank", "date", "downtime", "hours", "shares_restart", "prevents"]


class Ask(BaseModel):
    week: Week
    change: str = Field(max_length=30)


class Paste(BaseModel):
    week: Week
    text: str = Field(max_length=50_000)


def plain(errors: list[dict]) -> str:
    said = []
    for e in errors[:3]:
        where = [f"row {x + 1}" if isinstance(x, int) else str(x) for x in e["loc"] if x not in ("body", "week")]
        said.append(": ".join(filter(None, [", ".join(where), e["msg"].removeprefix("Value error, ")])))
    return ". ".join(said) + (f". And {len(errors) - 3} more." if len(errors) > 3 else ".")


@app.exception_handler(RequestValidationError)
def not_valid(_: Request, e: RequestValidationError) -> JSONResponse:
    return JSONResponse({"detail": plain(e.errors())}, 422)


@app.middleware("http")
async def small_bodies(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY
                                     or "transfer-encoding" in request.headers):
        return JSONResponse({"detail": "That is more than this page accepts (200 KB)."}, 413)
    return await call_next(request)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> Week:
    return sample.week(sample.monday(date.today()))


@app.post("/api/plan")
def post_plan(week: Week) -> dict:
    got = report(week)
    return {**got, "notes": notes.write(week, got)}


@app.post("/api/options")
def post_options(ask: Ask) -> dict:
    got = options.find(ask.week, ask.change)
    if got is None:
        raise HTTPException(404, "That change is no longer in the list.")
    return got


@app.post("/api/changes")
def read_changes(paste: Paste) -> Week:
    """Replaces the list of changes with pasted rows. One bad row and none is taken."""
    text = paste.text.strip().lstrip("\ufeff")
    first = text.split("\n", 1)[0]
    mark = max(",;\t", key=first.count)
    rows = list(csv.DictReader(io.StringIO(text), delimiter=mark))
    head = [h.strip().lower() for h in (csv.DictReader(io.StringIO(text), delimiter=mark).fieldnames or [])]
    if lost := [c for c in COLUMNS[:7] if c not in head]:
        raise HTTPException(422, f"The first line must name the columns. Missing: {', '.join(lost)}.")
    if not rows:
        raise HTTPException(422, "There are column names but no rows.")
    ids = {k.lower(): c.id for c in paste.week.clients for k in (c.id, c.name)}
    out, wrong = [], []
    for n, raw in enumerate(rows, 2):
        row = {(k or "").strip().lower(): v.strip() for k, v in raw.items() if isinstance(v, str)}
        row = {k: v for k, v in row.items() if k in COLUMNS and v}
        if row.get("client", "").lower() not in ids:
            wrong.append(f"Line {n}: no client is called '{row.get('client', '')[:40]}'")
            continue
        try:
            out.append(Change(**{**row, "client": ids[row["client"].lower()], "rank": row.get("rank", "").lower()}))
        except ValidationError as e:
            wrong.append(f"Line {n}: {plain(e.errors()[:1]).rstrip('.')}")
    if wrong:
        raise HTTPException(422, ". ".join(wrong[:5]) + ". Nothing was changed.")
    try:
        return Week.model_validate({**paste.week.model_dump(), "changes": [c.model_dump() for c in out]})
    except ValidationError as e:
        raise HTTPException(422, plain(e.errors()) + " Nothing was changed.") from None


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
