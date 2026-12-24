import csv
import io
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import check, run, sample, tickets
from .parse import MAX_ROWS, InputError

app = FastAPI(title="HR sync lockout check", docs_url=None, redoc_url=None, openapi_url=None)
MAX_BODY = 4_000_000


class Rules(BaseModel):
    match: Literal["email", "number", "number_email"] = "email"
    unknown: Literal["suspend", "leave"] = "suspend"


class Decision(BaseModel):
    kind: Literal["link", "contractor", "service", "left", "hold", "address", "handover", "row"]
    target: str = Field(max_length=300)
    worker: str = Field(default="", max_length=300)
    owner: str = Field(default="", max_length=300)
    until: str = Field(default="", max_length=20)
    email: str = Field(default="", max_length=300)


class Case(BaseModel):
    """Everything travels with each request. The server keeps none of it."""
    hr: str = Field(max_length=2_000_000)
    directory: str = Field(max_length=2_000_000)
    day: str = Field(max_length=10)
    rules: Rules = Field(default_factory=Rules)
    decisions: list[Decision] = Field(default_factory=list, max_length=MAX_ROWS)

    def data(self) -> dict:
        return {"hr": self.hr, "directory": self.directory, "day": self.day, "rules": self.rules.model_dump(),
                "decisions": [d.model_dump() for d in self.decisions]}


class First(Case):
    stop_after: int | None = Field(default=None, ge=0, le=MAX_ROWS)


class Step(BaseModel):
    account: str = Field(max_length=300)
    name: str = Field(default="", max_length=700)
    action: Literal["close", "reopen", "number", "create"]
    why: str = Field(default="", max_length=2000)
    number: str = Field(default="", max_length=300)
    first: str = Field(default="", max_length=300)
    last: str = Field(default="", max_length=300)
    department: str = Field(default="", max_length=300)
    status: Literal["waiting", "unknown", "done", "found", "refused"]
    read_back: bool = False
    call: str = Field(default="", max_length=400)
    answer: str = Field(default="", max_length=400)


class Resume(BaseModel):
    directory: str = Field(max_length=2_000_000)
    day: str = Field(max_length=10)
    steps: list[Step] = Field(max_length=3 * MAX_ROWS)


class Night(Case):
    yesterday: str = Field(max_length=2_000_000)
    brake: int = Field(ge=0, le=MAX_ROWS)
    mode: Literal["check", "left_only", "anyway"] = "check"


class Tomorrow(BaseModel):
    yesterday: str = Field(max_length=2_000_000)
    directory: str = Field(max_length=2_000_000)
    day: str = Field(max_length=10)
    kind: Literal["normal", "short"]


class Undo(BaseModel):
    directory: str = Field(max_length=2_000_000)
    accounts: list[str] = Field(min_length=1, max_length=MAX_ROWS)


class Question(Case):
    target: str = Field(max_length=300)
    tickets: str = Field(default="", max_length=2_000_000)


FIELDS = {"hr": "HR export", "directory": "Directory export", "tickets": "Tickets", "yesterday": "HR export", "brake": "Brake",
          "day": "Run date"}


@app.exception_handler(InputError)
async def refused(_: Request, e: InputError):
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def not_valid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = next((FIELDS[str(p)] for p in first["loc"] if str(p) in FIELDS), "Request")
    what = "larger than 2 MB" if first["type"] == "string_too_long" and where not in ("Request", "Run date") else "this value does not fit"
    return JSONResponse({"error": f"{where}: {what}"}, 422)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"error": "The request has no length"}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"error": "The files are too large: 4 MB together at most"}, 413)
    answer = await call_next(request)
    answer.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
    answer.headers["X-Content-Type-Options"] = "nosniff"
    answer.headers["Referrer-Policy"] = "no-referrer"
    answer.headers.setdefault("Cache-Control", "no-cache")
    return answer


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def get_sample():
    return sample.load()


@app.post("/api/check")
def post_check(c: Case):
    return check.evaluate(**c.data())


@app.post("/api/tickets")
def post_tickets(q: Question):
    result = check.evaluate(**{**q.data(), "decisions": [d for d in q.data()["decisions"] if d["target"] != q.target]})
    found = next((f for f in result["findings"] if f["target"] == q.target), None)
    if found is None:
        raise InputError("This account is no longer on the list")
    return tickets.read(found, q.tickets, q.day)


@app.post("/api/run")
def post_run(c: First):
    return run.first(**c.data(), stop_after=c.stop_after)


@app.post("/api/resume")
def post_resume(r: Resume):
    return run.resume(r.directory, [s.model_dump() for s in r.steps], r.day)


@app.post("/api/tomorrow")
def post_tomorrow(t: Tomorrow):
    return {"hr": run.tomorrow(t.yesterday, t.directory, t.day, t.kind)}


@app.post("/api/night")
def post_night(n: Night):
    return run.night(**n.data(), yesterday=n.yesterday, brake=n.brake, mode=n.mode)


@app.post("/api/undo")
def post_undo(u: Undo):
    return run.undo(u.directory, u.accounts)


def safe(value) -> str:
    """Keeps a spreadsheet from running a cell as a formula."""
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@app.post("/api/record")
def post_record(c: Case):
    r = check.evaluate(**c.data())
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["Part", "Account", "Name", "What", "Why", "Who answers", "Until"])
    names = {p["number"]: p["name"] for p in r["workers"]}

    def line(*cells):
        w.writerow([safe(x) for x in cells])
    line("Rules", "", "", check.MATCHES[c.rules.match], f"No HR row: {check.UNKNOWN[c.rules.unknown].lower()}", "", "")
    for d in c.decisions:
        line("Decision", d.target, "", d.kind, d.worker or d.email, names.get(d.owner, d.owner), d.until)
    for x in r["hr_corrections"]:
        line("Correct in HR", x["email"], x["name"], "work email", f"HR line {x['line']}, employee number {x['number']}", "", "")
    for f in r["findings"]:
        line("Still wrong", f["target"], f["name"], f["title"], f["why"], "", "")
    for h in r["held"]:
        line("Held", h["target"], h["name"], "no change", "waits for a decision", "", "")
    for x in r["changes"]:
        line("Change", x["account"], x["name"], x["action"], x["why"], "", "")
    return Response(out.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Cache-Control": "private, no-store",
                             "Content-Disposition": 'attachment; filename="sync-dry-run.csv"'})


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True, check_dir=False))
