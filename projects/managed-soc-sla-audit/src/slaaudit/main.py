import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, brief, contract, plan, reply, review, sample
from .errors import InputError
from .records import EVENTS, parse_cases, parse_events

app = FastAPI(title="Managed SOC SLA audit")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 3_000_000


class Month(BaseModel):
    """Everything the audit needs travels with each request. The server keeps none of it."""
    contract: str = Field(max_length=contract.MAX_CHARS)
    cases: str = Field(max_length=300_000)
    events: str = Field(max_length=2_000_000)
    clauses: dict[str, str | bool] = Field(default_factory=dict, max_length=10)
    evidence: list[dict[str, str]] = Field(default_factory=list, max_length=200)
    settings: plan.Settings = Field(default_factory=plan.Settings)


class Letter(Month):
    reply: str = Field(max_length=reply.MAX_CHARS)


@app.exception_handler(InputError)
def input_error(_: Request, e: InputError) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, status_code=422)


@app.exception_handler(RequestValidationError)
def field_error(_: Request, e: RequestValidationError) -> JSONResponse:
    # The default answer repeats the input, which may be megabytes or not valid JSON at all.
    return JSONResponse({"detail": [{"loc": x["loc"], "msg": x["msg"]} for x in e.errors()[:5]]}, status_code=422)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request must state its length"}, status_code=411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "The files are larger than 3 MB together"}, status_code=413)
    return await call_next(request)


def audit(m: Month):
    terms = contract.with_clauses(contract.parse(m.contract), m.clauses)
    cases = parse_cases(m.cases)
    log = parse_events(m.events, set(cases))
    rows = []
    for i, row in enumerate(m.evidence, 1):
        row = {k: row.get(k, "")[:200].strip() for k in ("case", "time", "by", "event", "detail", "reference", "proof")}
        if row["proof"] not in ("claimed", "confirmed"):
            raise InputError(f"Evidence {i}: proof must be claimed or confirmed")
        rows.append(row)
    log += reply.to_events(rows, cases)
    ruled = review.rulings(terms, cases, log)
    return terms, cases, log, ruled, review.review(terms, cases, log, ruled)


def visitor(request: Request) -> ai.Chat:
    return ai.gateway(request.headers.get("x-forwarded-for", "").split(",")[0])


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return {"contract": sample.text("contract.yaml"), "cases": sample.text("cases.csv"),
            "events": sample.text("events.csv"), "reply": sample.text("reply.txt"),
            "settings": plan.Settings().model_dump(), "model": ai.configured(),
            "vocabulary": [{"by": by, "event": e, "details": list(d or ())} for (by, e), d in EVENTS.items()]}


@app.post("/api/review")
def post_review(m: Month) -> dict:
    terms, cases, _, ruled, result = audit(m)
    return {**result, "plan": plan.decide(cases, ruled, terms, m.settings),
            "reading": terms.clauses, "contract_reading": contract.parse(m.contract).clauses,
            "month": terms.report_month, "service": terms.service, "time_zone": terms.time_zone,
            "customer_notice_hours": terms.customer_notice_hours}


@app.post("/api/reply")
def post_reply(m: Letter, request: Request) -> dict:
    cases = parse_cases(m.cases)
    return reply.read(m.reply, parse_events(m.events, set(cases)), visitor(request))


@app.post("/api/letter")
def post_letter(m: Month, request: Request) -> dict:
    result = audit(m)[4]
    if not result["totals"]["contest"]:
        return JSONResponse({"detail": "No case is contested, so there is nothing to write."}, status_code=409)
    return brief.write(brief.facts(result), visitor(request))


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
