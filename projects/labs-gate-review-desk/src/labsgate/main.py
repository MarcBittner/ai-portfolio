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
from .engine import plan
from .models import MAX_BETS, SKILLS, STANDARDS, Bet, Review, Rules, Strict

MAX_BODY = 1_500_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
LABELS = {
    "bar": "Bar", "claimed": "Share on the slide", "owner": "Process owner", "value_per_case": "Value of a kept answer",
    "cases_per_year": "Cases a year", "invoice": "Model invoice", "invited": "People invited", "squad_logins": "Squad logins",
    "missing": "Missing standards", "squad": "Squad", "needs": "Person-weeks needed", "log": "Log", "csv": "List of bets",
    "extension_weeks": "Longest extension", "gateway_pct": "Spend through the gateway", "min_people": "Fewest active people",
    "top_share_pct": "Largest share of one person", "handover_pct": "Cost of a handover", "agent": "agent engineers",
    "integration": "integration engineers", "validation": "validation specialists", "platform": "platform engineers",
    "east": "East", "west": "West", "name": "Name", "function": "Function", "stage": "Stage", "hub": "Hub", "asks": "Squad asks for",
}
KINDS = {"missing": "is missing", "string_too_short": "is empty", "too_long": f"has too many entries (at most {MAX_BETS} bets)",
         "string_pattern_mismatch": "may hold only letters, digits, - and _, at most 24",
         **dict.fromkeys(("int_from_float", "int_parsing", "int_type"), "must be a whole number"),
         **dict.fromkeys(("float_type", "float_parsing", "finite_number"), "must be a number")}
BOUNDS = {"greater_than_equal": ("ge", "must be at least"), "less_than_equal": ("le", "must be at most"),
          "string_too_long": ("max_length", "is too long; the most characters allowed are")}

app = FastAPI(title="Labs Gate Review Desk")


class CsvIn(Strict):
    csv: Annotated[str, Field(max_length=200_000)]


class BetsIn(Strict):
    bets: Annotated[list[Bet], Field(max_length=MAX_BETS)]


class NoteIn(Strict):
    review: Review
    bet: Annotated[str, Field(max_length=24)]


def explain(err: dict, body=None) -> str:
    loc = [x for x in err["loc"] if x not in ("body", "review", "hubs", "rules", "bench")]
    kind, ctx = err["type"], err.get("ctx") or {}
    if kind == "json_invalid":
        return "The request could not be read."
    who = ""
    if len(loc) > 1 and loc[0] == "bets" and isinstance(loc[1], int):
        try:
            who = str((body.get("review") or body)["bets"][loc[1]]["name"])[:60]
        except (KeyError, TypeError, IndexError, AttributeError):
            who = f"Bet {loc[1] + 1}"
        loc = loc[2:]
    where = ", ".join(LABELS.get(x, str(x)) for x in loc if isinstance(x, str) and x != "[key]")
    if kind in BOUNDS:
        key, text = BOUNDS[kind]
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


@app.exception_handler(table.BadTable)
async def bad_table(_: Request, exc: table.BadTable):
    return refuse(str(exc))


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return refuse("The request has no length.", 411)
        if int(size) > MAX_BODY:
            return refuse("That is too much for one request. The log may hold up to 1 MB.", 413)
    response = await call_next(request)
    if not request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample():
    q = Review(bets=sample.BETS, log=sample.LOG, hubs=sample.HUBS, rules=Rules())
    return {"review": q.model_dump(), "model": notes.gateway() is not None, "standards": STANDARDS, "skills": SKILLS}


@app.post("/api/review")
def post_review(q: Review):
    p = plan(q)
    by_id, names = {b.id: b for b in q.bets}, {b.id: b.name for b in q.bets}
    rows = [{**asdict(r), "why": words.why(by_id[r.id], r, q), "next": words.next_step(by_id[r.id], r),
             "checks": words.checks(by_id[r.id], r, q),
             "extension": words.extension(by_id[r.id], r, q.rules.extension_weeks) if r.cases and r.evidence == "open" else None}
            for r in p.bets]
    return {**asdict(p), "bets": rows, "headline": words.headline(q, p), "change": words.change(p, names),
            "hire": words.hire(p, names), "minutes": words.minutes(q, p)}


@app.post("/api/note")
def post_note(q: NoteIn):
    p = plan(q.review)
    r = next((r for r in p.bets if r.id == q.bet), None)
    if r is None:
        return refuse("That bet is not in the review.", 404)
    return notes.write(next(b for b in q.review.bets if b.id == q.bet), r, q.review, notes.gateway())


@app.post("/api/bets-to-csv")
def bets_to_csv(q: BetsIn):
    return {"csv": table.bets_to_csv(q.bets)}


@app.post("/api/bets-from-csv")
def bets_from_csv(q: CsvIn):
    return {"bets": [b.model_dump() for b in table.bets_from_csv(q.csv, explain)]}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
