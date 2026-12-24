"""HTTP layer. The server keeps nothing: every call brings the tables it works on."""

import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .cause import shared_cause
from .checks import report
from .notes import team_notes
from .portal import try_logins
from .repair import decide, replay_everything, run_safe
from .sample import sample_settings, sample_tables
from .tables import COLUMNS, BadRows, Settings, Tables, clean_tables, parse_csv

MAX_BODY = 6_000_000


class Entry(BaseModel):
    request_id: str = Field(max_length=200)
    op: str = Field(max_length=40)
    state: Literal["done", "unknown", "settled", "found", "absent", "decided"]
    text: str = Field(max_length=1000)
    ref: str = Field("", max_length=200)


class Work(BaseModel):
    tables: dict[str, list[dict[str, str]]]
    settings: Settings
    journal: list[Entry] = Field(default=[], max_length=10_000)

    def read(self) -> tuple[Tables, Settings, list[dict]]:
        return clean_tables(self.tables), self.settings, [e.model_dump() for e in self.journal]


class RepairWork(Work):
    project_system: Literal["answers", "silent_after_save", "silent_before_save"] = "answers"


class DecideWork(Work):
    request_id: str = Field(max_length=200)
    choice: dict[str, str]


class Csv(BaseModel):
    table: str = Field(max_length=40)
    text: str = Field(max_length=2_000_000)


# What the page calls the fields of the rules.
LABELS = {"as_of": "Check as of", "language_map": "Language map", "deal_minutes": "Request to CRM deal",
          "project_minutes": "Payment to project", "invoice_minutes": "Project to invoice",
          "email_minutes": "Project to confirmation"}

app = FastAPI(title="Paid Request Recovery Desk")


@app.middleware("http")
async def limit_body(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY or "content-length" not in request.headers):
        return JSONResponse({"errors": ["That is more than 6 MB. Send fewer rows."]}, 413)
    return await call_next(request)


@app.exception_handler(BadRows)
async def bad_rows(_: Request, e: BadRows):
    return JSONResponse({"errors": e.errors}, 422)


@app.exception_handler(ValueError)
async def bad_value(_: Request, e: ValueError):
    return JSONResponse({"errors": [str(e)]}, 409)


@app.exception_handler(RequestValidationError)
async def bad_shape(_: Request, e: RequestValidationError):
    return JSONResponse({"errors": [f"{LABELS.get(x['loc'][-1], x['loc'][-1])}: {x['msg'].removeprefix('Value error, ')}" for x in e.errors()[:5]]}, 422)


def view(tables: Tables, s: Settings, journal: list[dict]) -> dict:
    unanswered = frozenset(j["ref"] for j in journal if j["state"] == "unknown")
    rep, cause, portal = report(tables, s, unanswered), shared_cause(tables, s), try_logins(tables, s)
    return {"tables": tables, "settings": s.model_dump(), "journal": journal, "report": rep, "cause": cause,
            "notes": team_notes(rep, cause, portal["leaks"], s),
            "open_question": bool(unanswered)}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return view(sample_tables(), sample_settings(), []) | {"columns": COLUMNS}


@app.post("/api/check")
def check(w: Work):
    return view(*w.read())


@app.post("/api/repair")
def repair(w: RepairWork):
    tables, s, journal = w.read()
    out = run_safe(tables, s, journal, w.project_system)
    return view(out["tables"], s, out["journal"]) | {"stopped": out["stopped"]}


@app.post("/api/decide")
def decision(w: DecideWork):
    tables, s, journal = w.read()
    if any(j["state"] == "unknown" for j in journal):
        raise ValueError("One call is still without an answer. Settle that first.")
    out = decide(tables, s, journal, w.request_id, w.choice)
    return view(out["tables"], s, out["journal"])


@app.post("/api/compare")
def compare(w: Work):
    tables, s, _ = w.read()
    return replay_everything(tables, s)


@app.post("/api/logins")
def logins(w: Work):
    tables, s, _ = w.read()
    return try_logins(tables, s)


@app.post("/api/csv")
def read_csv(c: Csv):
    return {"rows": parse_csv(c.table, c.text)}


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "out"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
