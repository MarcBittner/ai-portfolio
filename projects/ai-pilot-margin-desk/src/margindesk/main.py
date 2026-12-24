import os
from dataclasses import asdict
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from . import notes, sample, table, words
from .engine import BadReview, live_share, review
from .models import MAX_PILOTS, Pilot, ReviewRequest, Strict

MAX_BODY = 300_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
LABELS = {
    "order_value": "Average order", "product_cost_pct": "Product cost", "payment_fee_pct": "Payment fee",
    "shipping_cost": "Shipping and packing", "build_weeks": "Build weeks", "cash": "One-off cash",
    "rollouts_per_team": "Rollouts per team", "sureness": "How sure", "ai": "group with the tool",
    "control": "group without the tool", "units": "people", "successes": "successes", "giveaways": "discounts or spend",
    "annual_units": "volume a year", "orders_per_success": "orders per success", "minutes_per_success": "minutes per success",
    "hourly_cost": "hourly cost", "budget_cut": "budget cut", "run_cost": "running cost", "setup_cost": "one-off cost",
    "claim": "claim", "name": "name", "team": "team", "comparison": "comparison", "value_kind": "kind of value",
    "safety": "safety check", "checked": "results checked", "bad": "bad results", "limit_pct": "limit",
    "unit_name": "who is counted", "success_name": "what counts as a success", "text": "Note", "csv": "Table",
}
KINDS = {
    "missing": "is missing", "int_from_float": "must be a whole number", "int_parsing": "must be a whole number",
    "int_type": "must be a whole number", "float_type": "must be a number", "float_parsing": "must be a number",
    "finite_number": "must be a number", "string_too_short": "is empty", "too_long": f"A review holds at most {MAX_PILOTS} pilots",
}

app = FastAPI(title="AI Pilot Margin Desk")


class NoteRequest(Strict):
    text: Annotated[str, Field(min_length=1, max_length=6000)]


class CsvIn(Strict):
    csv: Annotated[str, Field(max_length=100_000)]


class PilotsIn(Strict):
    pilots: Annotated[list[Pilot], Field(max_length=MAX_PILOTS)]


def explain(err: dict, body=None) -> str:
    loc = [x for x in err["loc"] if x != "body"]
    kind, ctx = err["type"], err.get("ctx") or {}
    if kind == "json_invalid" or not loc:
        return "The request could not be read."
    who = ""
    if loc[:1] == ["pilots"]:
        if len(loc) > 1 and isinstance(loc[1], int):
            try:
                who = str(body["pilots"][loc[1]]["name"])[:80] or f"Pilot {loc[1] + 1}"
            except (KeyError, TypeError, IndexError):
                who = f"Pilot {loc[1] + 1}"
        loc = loc[2:]
    where = ", ".join(LABELS.get(x, str(x)) for x in loc if isinstance(x, str) and x not in ("economics", "limits"))
    bounds = {"greater_than_equal": ("ge", "must be at least"), "greater_than": ("gt", "must be more than"),
              "less_than_equal": ("le", "must be at most"), "less_than": ("lt", "must be less than"),
              "string_too_long": ("max_length", "is too long; the most characters allowed are")}
    if kind in bounds:
        key, text = bounds[kind]
        what = f"{text} {ctx[key]:,.15g}"
    elif kind == "value_error":
        what = str(ctx.get("error", err["msg"]))
    elif kind == "literal_error":
        what = f"must be {ctx.get('expected', 'one of the choices')}"
    else:
        what = KINDS.get(kind, "is not valid")
    return ": ".join(x for x in (", ".join(x for x in (who, where) if x), what) if x) + "."


def refuse(text: str, status: int = 422) -> JSONResponse:
    return JSONResponse({"error": text}, status)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError):
    return refuse(explain(exc.errors()[0], exc.body))


@app.exception_handler(BadReview)
@app.exception_handler(table.BadTable)
async def bad(_: Request, exc: ValueError):
    return refuse(str(exc))


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return refuse("The request has no length.", 411)
        if int(size) > MAX_BODY:
            return refuse("That is too much text for one request.", 413)
    response = await call_next(request)
    if not request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    return {"economics": sample.ECONOMICS, "limits": sample.LIMITS, "note": sample.NOTE,
            "pilots": [Pilot(**p).model_dump() for p in sample.PILOTS], "model": notes.gateway() is not None}


@app.post("/api/review")
def post_review(q: ReviewRequest):
    r = review(q.economics, q.limits, q.pilots)
    by_id = {p.id: p for p in q.pilots}
    r.pilots.sort(key=lambda a: (-a.counted if a.decision in ("scale", "queue") else 0, -by_id[a.id].claim))
    texts = {a.id: {"why": words.why(by_id[a.id], a, r, q.limits, by_id), "next_step": words.next_step(by_id[a.id], a)}
             for a in r.pilots}
    rows = []
    for a in r.pilots:
        p, d = by_id[a.id], asdict(a)
        d["bridge"] = [{**s, "label": words.STEPS[s["key"]]} for s in d["bridge"]]
        d["also"] = [words.reason_text(x, p, a) for x in a.also]
        rows.append({**d, **texts[a.id], "live_weeks": 52 * live_share(p)})
    return {**asdict(r), "pilots": rows, "order_margin": q.economics.order_margin,
            "memo": words.memo(r, q.limits, by_id, texts)}


@app.post("/api/read-note")
def read_note(q: NoteRequest):
    return notes.read(q.text, notes.gateway())


@app.post("/api/to-csv")
def to_csv(q: PilotsIn):
    return {"csv": table.to_csv(q.pilots)}


@app.post("/api/from-csv")
def from_csv(q: CsvIn):
    return {"pilots": [p.model_dump() for p in table.from_csv(q.csv, explain)]}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
