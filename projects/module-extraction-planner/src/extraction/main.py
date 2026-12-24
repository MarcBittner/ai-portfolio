"""The API keeps nothing: every request carries the log, the plan and the reader's choices."""
import os
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .advice import Choices, advise
from .contract import contracts
from .drill import DESIGNS, drill
from .errors import InputError
from .log import parse_log
from .note import note
from .plan import parse_plan

MAX_BODY = 2_000_000
MAX_PLAN = 100_000
SAMPLE = Path(__file__).parent / "sample"
DIST = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

app = FastAPI(title="Module extraction planner", version="0.1.0")


class AnalyseRequest(BaseModel):
    log: str = Field(max_length=MAX_BODY)
    plan: str = Field(max_length=MAX_PLAN)
    choices: Choices = Choices()


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return JSONResponse({"where": "log", "message": "Send a Content-Length header."}, 411)
        if int(length) > MAX_BODY:
            return JSONResponse({"where": "log", "message": "Log and plan together may be 2 MB. Send a shorter log."}, 413)
    return await call_next(request)


@app.exception_handler(InputError)
async def input_error(_: Request, e: InputError):
    return JSONResponse({"where": e.where, "message": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def request_error(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    path = [str(p) for p in first["loc"][1:]]
    where = path[0] if path and path[0] in ("log", "plan", "choices") else "log"
    if first["type"] == "string_too_long" and where == "plan":
        message = f"The plan may be {MAX_PLAN:,} characters. Send a shorter one."
    else:
        message = f"{'.'.join(path) or 'request'}: {first['msg']}"
    return JSONResponse({"where": where, "message": message}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {"log": (SAMPLE / "statements.log").read_text(), "plan": (SAMPLE / "plan.yml").read_text()}


@app.post("/api/analyse")
def analyse(body: AnalyseRequest):
    log = parse_log(body.log)
    report = advise(log, parse_plan(body.plan), body.choices)
    drills, modules = {}, []
    for m in report.modules:
        row = asdict(m)
        del row["boundary"]["inside"]
        for w, out in zip(m.boundary.work, row["boundary"]["work"], strict=True):
            if w.kind == "shared":
                out["shape"] = "-".join(str(int(x)) for x in w.shape)
                drills[out["shape"]] = {d: [asdict(r) for r in drill(d, *w.shape)] for d in DESIGNS}
        modules.append({**row, "contracts": contracts(m.boundary), "note": note(report, m)})
    plan = report.plan
    return {
        "next": report.next, "modules": modules, "roadmap": report.roadmap, "unowned": report.unowned,
        "warnings": report.warnings, "drills": drills, "starts_on": plan.starts_on, "horizon": plan.horizon_weeks,
        "engineers": plan.team.engineers, "focus": plan.team.focus, "rates": plan.rates.model_dump(),
        "evidence": {"statements": log.statements, "transactions": len(log.transactions),
                     "first": log.first, "last": log.last},
    }


if DIST.is_dir():
    app.mount("/", StaticFiles(directory=DIST, html=True))
