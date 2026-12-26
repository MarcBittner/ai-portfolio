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


LABELS = {"slo": "availability target", "reserve_pct": "reserve", "notice_days": "notice", "window_days": "change windows",
          "freeze_from": "freeze, first day", "freeze_to": "freeze, last day", "title": "name", "hours": "work or hours",
          "rank": "kind", "incidents": "outages", "minutes": "minutes down", "note": "what happened",
          "days": "days allowed", "points": "points lost", "start": "first day of the plan",
          "shares_restart": "can share a restart"}


def said(e: dict) -> str:
    kind, ctx = e["type"], e.get("ctx", {})
    if kind.startswith("date"):
        return "is not a date"
    words = {"greater_than_equal": "must be at least {ge:g}", "greater_than": "must be more than {gt:g}",
             "less_than_equal": "must be at most {le:g}", "string_too_short": "must not be empty",
             "string_too_long": "must be at most {max_length} characters", "too_long": "has more than {max_length} rows",
             "too_short": "must have at least {min_length} row", "int_from_float": "must be a whole number",
             "float_parsing": "is not a number", "bool_parsing": "must be yes or no",
             "literal_error": "must be one of {expected}"}
    return words[kind].format(**ctx) if kind in words else e["msg"].removeprefix("Value error, ")


def plain(errors: list[dict]) -> str:
    out = []
    for e in errors[:3]:
        loc = [x for x in e["loc"] if x not in ("body", "week")]
        where = [f"row {x + 1}" if isinstance(x, int) else "day" if x == "date" and "incidents" in loc
                 else LABELS.get(x, x) for x in loc]
        out.append(": ".join(filter(None, [", ".join(where), said(e)])))
    return ". ".join(out) + (f". And {len(errors) - 3} more." if len(errors) > 3 else ".")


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
