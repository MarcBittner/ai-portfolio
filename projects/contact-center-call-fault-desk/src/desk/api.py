import csv
import io
from pathlib import Path
from typing import Annotated

from fastapi import Body, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from .calls import TICKETS, replay
from .diagnose import diagnose, failed
from .report import incident_report

app = FastAPI(title="Contact center call fault desk", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"
MAX_CSV = 100_000
NUMBERS = ("seconds", "packets_to_agent", "packets_from_agent", "wait_seconds", "agents_free", "lookup_ms", "refresh_response")
TEXTS = ("call_id", "site", "path", "queue", "ended_by", "answered", "caller_number", "number_on_file", "ticket_requester")
COLUMNS = TEXTS + NUMBERS
SHOWN = 12


class BadInput(Exception):
    def __init__(self, field: str, message: str):
        self.field, self.message = field, message


@app.exception_handler(BadInput)
def bad_input(_: Request, e: BadInput):
    return JSONResponse({"error": {"field": e.field, "message": e.message}}, status_code=422)


@app.exception_handler(RequestValidationError)
def bad_body(_: Request, __: RequestValidationError):
    return JSONResponse({"error": {"field": "body", "message": "Send a JSON object."}}, status_code=422)


def summary(calls: list[dict]) -> dict:
    bad = [c for c in calls if failed(c)]
    good = [c for c in calls if not failed(c)]
    return {"total": len(calls), "failed": len(bad), "findings": diagnose(calls), "sample": (bad + good)[:SHOWN], "bad_ids": [c["call_id"] for c in bad]}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/tickets")
def tickets():
    return [{"id": k, **{f: t[f] for f in ("title", "report", "settings", "path", "failover")}} for k, t in TICKETS.items()]


@app.post("/api/replay")
def run(body: Annotated[dict, Body()]):
    ticket = TICKETS.get(str(body.get("ticket")))
    if not ticket:
        raise BadInput("ticket", "Unknown ticket.")
    given = body.get("settings") or {}
    if not isinstance(given, dict):
        raise BadInput("settings", "Settings must be an object.")
    known = {s["key"]: s["options"] for s in ticket["settings"]}
    for key, value in given.items():
        if key not in known or value not in known[key]:
            raise BadInput(str(key)[:40], "Not one of the offered settings.")
    settings = {k: given.get(k, options[0]) for k, options in known.items()}
    before = summary(replay(body["ticket"], {k: o[0] for k, o in known.items()}))
    after = summary(replay(body["ticket"], settings))
    return {"settings": settings, "before": before, "after": after, "report": incident_report(ticket, before, after, settings)}


def parse(text: str) -> list[dict]:
    rows = csv.DictReader(io.StringIO(text.strip()))
    missing = [c for c in COLUMNS if c not in (rows.fieldnames or [])]
    if missing:
        raise BadInput("csv", f"Missing column: {missing[0]}.")
    calls = []
    for line, row in enumerate(rows, start=2):
        call = {k: (row[k] or "").strip() for k in TEXTS}
        for k in NUMBERS:
            value = (row[k] or "").strip()
            if k == "refresh_response" and not value:
                call[k] = None
            elif value.isascii() and value.isdigit() and len(value) <= 9:
                call[k] = int(value)
            else:
                raise BadInput("csv", f"Line {line}: {k} must be a whole number.")
        if call["answered"].lower() not in ("yes", "no"):
            raise BadInput("csv", f"Line {line}: answered must be yes or no.")
        call["answered"] = call["answered"].lower() == "yes"
        calls.append(call)
    if not calls:
        raise BadInput("csv", "Add at least one call below the header line.")
    return calls


def to_csv(calls: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, COLUMNS, lineterminator="\n")
    writer.writeheader()
    for c in calls:
        writer.writerow(c | {"answered": "yes" if c["answered"] else "no", "refresh_response": c["refresh_response"] or ""})
    return out.getvalue()


@app.get("/api/example")
def example():
    k = "drops-at-15-min"
    return {"csv": to_csv(replay(k, {s["key"]: s["options"][0] for s in TICKETS[k]["settings"]}))}


@app.post("/api/check")
def check(body: Annotated[dict, Body()]):
    text = body.get("csv")
    if not isinstance(text, str) or not text.strip():
        raise BadInput("csv", "Paste call records first.")
    if len(text) > MAX_CSV:
        raise BadInput("csv", "Paste at most 100,000 characters.")
    return summary(parse(text))
