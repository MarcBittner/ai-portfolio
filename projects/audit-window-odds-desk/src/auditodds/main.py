import csv
import io
import os
from dataclasses import replace
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

from . import brief, plan, records
from .records import BY_ID, CONTROLS, FILES, BadFile, Table

SAMPLE = Path(__file__).parent / "sample"
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
MAX_TEXT = 3_000_000
MAX_BODY = 8_000_000
YEARS = 3

app = FastAPI(title="Audit window odds desk")


@app.middleware("http")
async def small_enough(request: Request, call_next):
    """Refuses a request that would fill the memory, before any of it is read."""
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"error": "The request does not say how large it is"}, status_code=411)
        if int(size) > MAX_BODY:
            return JSONResponse({"error": "The five tables together are larger than 8 MB"}, status_code=413)
    return await call_next(request)


@lru_cache
def sample() -> dict[str, str]:
    return {k: (SAMPLE / f"{k}.csv").read_text() for k in FILES}


class Files(BaseModel):
    changes: str = Field(max_length=MAX_TEXT)
    leavers: str = Field(max_length=MAX_TEXT)
    findings: str = Field(max_length=MAX_TEXT)
    vendors: str = Field(max_length=MAX_TEXT)
    contracts: str = Field(max_length=MAX_TEXT)


class Base(BaseModel):
    files: Files | None = None
    today: date = date(2026, 11, 16)

    def texts(self) -> dict[str, str]:
        return self.files.model_dump() if self.files else sample()

    @model_validator(mode="after")
    def sensible_today(self):
        if not 2000 < self.today.year < 2100:
            raise ValueError("Today must be a year from 2001 to 2099")
        return self


class Ask(Base):
    last_report_end: date = date(2026, 1, 31)
    start: date = date(2026, 2, 1)
    end: date = date(2027, 1, 31)
    budget: float = Field(14, ge=0, le=1000)
    largest_sample: int = Field(25, ge=5, le=200)
    longest_gap: int = Field(90, ge=0, le=365)
    report_after: int = Field(42, ge=0, le=365)
    days: dict[str, float] = {}
    letters: list[str] = Field(default=[], max_length=1000)
    # The plan on the screen; without it the best one is shown.
    chosen_start: date | None = None
    chosen_end: date | None = None
    fixes: list[str] | None = None

    @model_validator(mode="after")
    def makes_sense(self):
        for a, b in ((self.start, self.end), (self.chosen_start or self.start, self.chosen_end or self.end)):
            if not plan.long_enough(a, b):
                raise ValueError(f"The audit window must be at least {plan.SHORTEST} months long")
            if b > a + timedelta(days=366 * YEARS):
                raise ValueError(f"The audit window can be at most {YEARS} years long")
        if self.end > self.today + timedelta(days=366):
            raise ValueError("The window may end at most a year from today")
        if self.last_report_end >= self.start:
            raise ValueError("The last report must end before the planned window starts")
        for k, v in self.days.items():
            if k not in BY_ID or not 0 <= v <= 1000:
                raise ValueError("Engineering days must be from 0 to 1,000 for a known control")
        if any(f not in BY_ID for f in self.fixes or []):
            raise ValueError("Unknown control in the list of fixes")
        return self


class Late(Base):
    control: str
    id: str = Field(max_length=200)


@app.exception_handler(BadFile)
def bad_file(_, e: BadFile):
    return JSONResponse({"error": str(e)}, status_code=422)


@app.exception_handler(RequestValidationError)
def bad_request(_, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(x) for x in first["loc"][1:]).replace("_", " ")
    message = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"error": f"{where.capitalize()}: {message}" if where else message}, status_code=422)


@app.api_route("/health", methods=["GET", "HEAD"])
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample_files():
    return JSONResponse(sample(), headers={"Cache-Control": "private, no-store"})


def weeks(items: list[records.Item], control: str, first: date, last: date) -> list[list[int]]:
    """Records and failures per week since `first`."""
    out = [[0, 0] for _ in range((last - first).days // 7 + 1)]
    for i in items:
        if i.control == control and not i.pending and first <= i.day <= last:
            slot = out[(i.day - first).days // 7]
            slot[0] += 1
            slot[1] += not i.ok
    return out


@app.post("/api/desk")
def desk(ask: Ask):
    items, deals = records.read_all(ask.texts(), ask.today)
    accepted = set(ask.letters)
    forbid = [d.customer for d in deals if d.no_gap]
    deals = [d if d.customer not in accepted else replace(d, no_gap=False) for d in deals]
    s = plan.Settings(
        ask.today,
        ask.last_report_end,
        ask.start,
        ask.end,
        ask.budget,
        ask.largest_sample,
        ask.longest_gap,
        ask.report_after,
        ask.days,
    )
    found = plan.search(items, deals, s)
    best = found["best"]
    if ask.fixes is None:
        start, end, fixes = best["start"], best["end"], frozenset(best["fixes"])
    else:
        start, end, fixes = ask.chosen_start or ask.start, ask.chosen_end or ask.end, frozenset(ask.fixes)
    rows, chosen = plan.evaluate(items, deals, s, start, end, fixes)
    _, planned = plan.evaluate(items, deals, s, s.start, s.end, frozenset())
    for p in (chosen, planned, best, found["ask"]):
        if p:
            p["left_out"] = plan.left_out(items, p["start"], s)
    starts, ends = plan.windows(s)
    first, last = s.start, max(ends)
    return {
        "chosen": chosen,
        "planned": planned,
        "best": best,
        "ask": found["ask"],
        "forbid_gap": forbid,
        "tried": found["tried"],
        "over_budget": chosen["days"] > s.budget,
        "starts": [d for d in starts if plan.long_enough(d, end)],
        "ends": [d for d in ends if plan.long_enough(start, d)],
        "first": first,
        "last": last,
        "today": s.today,
        "controls": [
            {
                "id": c.id,
                "name": c.name,
                "rule": c.rule,
                "criteria": c.criteria,
                "iso": c.iso,
                "fix": c.fix,
                "days": s.cost(c.id),
                "works_from": s.today + timedelta(days=c.lead),
                "qualifies": c.qualifies,
                "population": population,
                "failures": failures,
                "failed": len(failed),
                "coming": coming,
                "sample": n,
                "clean": o.clean,
                "noted": o.noted,
                "fails": o.fails,
                "weeks": weeks(items, c.id, first, last),
                "records": [
                    {"id": i.id, "day": i.day, "what": i.what, "reason": i.reason}
                    for i in sorted(failed, key=lambda i: (i.day, i.id))[:200]
                ],
                "fixable": plan.tally(items, c.id, c.lead, s, s.start, last, False)[3] > 0,
            }
            for c, population, failures, failed, coming, n, o in rows
        ],
        "board": brief.brief(rows, chosen, planned, found["ask"], s),
    }


TODAYS = {
    "CHG-1": ("changes", {"approver": "security-review", "approved_at": ""}),
    "CHG-2": ("changes", {"scan": "pass", "scan_at": ""}),
    "ACC-1": ("leavers", {"removed_at": ""}),
    "VUL-1": ("findings", {"accepted_at": ""}),
    "VEN-1": ("vendors", {"reviewed_at": ""}),
}


@app.post("/api/late-evidence")
def late_evidence(late: Late):
    """Adds evidence dated today to one failed record and runs the same rule again."""
    if late.control not in TODAYS:
        raise BadFile("There is no such control")
    key, new = TODAYS[late.control]
    table = Table(key, late.texts()[key])
    row = next((r for _, r in table.rows if r[FILES[key][0]] == late.id), None)
    if row is None:
        raise BadFile("There is no such record")
    reader = {
        "changes": records.changes,
        "leavers": records.leavers,
        "findings": records.findings,
        "vendors": records.vendors,
    }
    tested = [i for i in reader[key](table, late.today) if i.control == late.control and i.id == late.id]
    if not any(not i.ok and not i.pending for i in tested):
        raise BadFile("This record has not failed")
    if late.control == "ACC-1" and row["removed_at"]:
        return {"ok": False, "reason": "The access is already gone. Nothing dated today changes when it went"}
    row.update({k: v or f"{late.today}T09:00Z" for k, v in new.items()})
    text = io.StringIO()
    w = csv.DictWriter(text, FILES[key], extrasaction="ignore")
    w.writeheader()
    w.writerow(row)
    again = next(i for i in reader[key](Table(key, text.getvalue()), late.today) if i.control == late.control)
    return {"ok": again.ok, "reason": again.reason}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")

assert {c.id for c in CONTROLS} == set(TODAYS)
