import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from . import note
from .bench import IN_USE, bench, moments, simulate
from .case import SAMPLE, SAMPLE_NOTE, Case, Scenario, Strict, Version

MAX_BODY = 300_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
app = FastAPI(title="Injury records agent bench")


class BenchAsk(Strict):
    case: Case
    test: Version
    notes: list[Scenario] = Field(default_factory=list, max_length=20)


class RunAsk(Strict):
    case: Case
    test: Version
    scenario: Scenario


class ReadAsk(Strict):
    case: Case
    note: str = Field(min_length=1, max_length=2000)


LABELS = {"accident": "accident date", "corrected_accident": "corrected accident date", "corrected_bill": "corrected bill",
          "extra_provider": "provider the client forgets", "days": "days to answer", "channel": "reached by"}
LISTS = {"providers": "provider", "visits": "visit", "notes": "operator test", "changes": "change"}


def place(loc) -> str:
    """("body", "case", "providers", 0, "days") becomes "Provider 1, days to answer"."""
    loc = [x for x in loc if x not in ("body", "case")]
    out = []
    for i, x in enumerate(loc):
        if isinstance(x, int):
            out[-1] = f"{LISTS.get(loc[i - 1], loc[i - 1])} {x + 1}"
        else:
            out.append(LABELS.get(x, str(x)))
    return ", ".join(out)


def reason(err) -> str:
    kind, ctx = err["type"], err.get("ctx", {})
    if kind.startswith("date"):
        return "must be a real date"
    if kind in ("string_too_short", "missing"):
        return "must not be empty"
    if kind == "string_too_long":
        return f"must be at most {ctx['max_length']} characters"
    if kind == "less_than_equal":
        return f"must be {ctx['le']:,.0f} or less"
    if kind == "greater_than_equal":
        return f"must be {ctx['ge']:,.0f} or more"
    if kind == "too_long":
        return f"must have at most {ctx['max_length']} entries"
    if kind == "too_short":
        return "must have at least one entry"
    return "cannot be read" if kind != "value_error" else err["msg"].removeprefix("Value error, ")


class CapBody:
    """Refuses a body over the cap, also when no length was announced."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.inner(scope, receive, send)
        parts, size, more = [], 0, True
        while more:
            msg = await receive()
            if msg["type"] == "http.disconnect":
                return None
            size += len(msg.get("body", b""))
            if size > MAX_BODY:
                return await JSONResponse({"error": "That is over 300 KB, more than this page takes."}, 413)(scope, receive, send)
            parts.append(msg.get("body", b""))
            more = msg.get("more_body", False)
        whole = [{"type": "http.request", "body": b"".join(parts), "more_body": False}]

        async def again():
            return whole.pop() if whole else await receive()

        return await self.inner(scope, again, send)


app.add_middleware(CapBody)


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, e: RequestValidationError):
    err = e.errors()[0]
    where, what = place(err["loc"]), reason(err)
    text = f"{where}: {what}." if where else f"{what}."
    return JSONResponse({"error": text[:1].upper() + text[1:]}, 422)


class UnknownStep(Exception):
    pass


@app.exception_handler(UnknownStep)
async def unknown_step(_: Request, e: UnknownStep):
    return JSONResponse({"error": "This case has no such step. Choose the step again."}, 422)


def known(case: Case, scenarios):
    ids = {m["id"] for m in moments(case)}
    if any(s.moment not in ids or (s.also and s.also.moment not in ids) for s in scenarios):
        raise UnknownStep


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    return {"case": SAMPLE, "note": SAMPLE_NOTE, "in_use": IN_USE}


@app.post("/api/bench")
def run_bench(ask: BenchAsk):
    known(ask.case, ask.notes)
    return bench(ask.case, IN_USE, ask.test, ask.notes)


@app.post("/api/run")
def run_one(ask: RunAsk):
    known(ask.case, [ask.scenario])
    return {"in_use": simulate(ask.case, IN_USE, ask.scenario), "test": simulate(ask.case, ask.test, ask.scenario)}


@app.post("/api/read")
async def read_note(ask: ReadAsk):
    return await note.read(ask.case, ask.note)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
