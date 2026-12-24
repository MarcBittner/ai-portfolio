"""HTTP layer. The server keeps nothing: every call brings the exports it works on."""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .note import monday_note, repair_text, rule_text
from .plan import Costs, best_rule, plan
from .replay import Rule, replay
from .tables import COLUMNS, BadRows, read_tables

MAX_BODY = 2_000_000
SAMPLE = Path(__file__).parent / "sample"
SAMPLE_RULE = Rule(failed=True, reruns="hold", flicker_percent=25, unproven=False, scope="changed",
                   hold_hours=6, sev1_hours=80)
SAMPLE_COSTS = Costs(days=10, new_test=4, stronger_test=2, steady_test=2, working_env=3)
# What the page calls the fields.
LABELS = {"flicker_percent": "Noisy from", "hold_hours": "Hours one hold costs", "sev1_hours": "Extra hours a Sev 1 counts for",
          "days": "Engineer days to spend", "new_test": "First test for a flow", "stronger_test": "Make a green test check more",
          "steady_test": "Steady a noisy test", "working_env": "Working environment"}


class Tables(BaseModel):
    releases: str = Field(max_length=MAX_BODY)
    results: str = Field(max_length=MAX_BODY)
    escapes: str = Field(max_length=MAX_BODY)


class Work(BaseModel):
    tables: Tables
    rule: Rule


class PlanWork(Work):
    costs: Costs


app = FastAPI(title="Release Gate Rule Replay")


@app.middleware("http")
async def limit_body(request: Request, call_next):
    length = request.headers.get("content-length", "")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY):
        return JSONResponse({"errors": ["That is more than 2 MB. Send fewer rows."]}, 413)
    return await call_next(request)


@app.exception_handler(BadRows)
async def bad_rows(_: Request, e: BadRows):
    return JSONResponse({"errors": e.errors}, 422)


@app.exception_handler(RequestValidationError)
async def bad_shape(_: Request, e: RequestValidationError):
    return JSONResponse({"errors": [f"{LABELS.get(x['loc'][-1], x['loc'][-1])}: {x['msg']}" for x in e.errors()[:5]]}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {"tables": {n: (SAMPLE / f"{n}.csv").read_text() for n in COLUMNS},
            "rule": SAMPLE_RULE.model_dump(), "costs": SAMPLE_COSTS.model_dump()}


@app.post("/api/replay")
def run_replay(w: PlanWork):
    data = read_tables(w.tables.model_dump())
    out, repairs = replay(data, w.rule), plan(data, w.rule, w.costs)
    for c in repairs["chosen"] + repairs["left"]:
        c["text"] = repair_text(c)
    return out | {"plan": repairs, "rule_text": rule_text(w.rule), "note": monday_note(out, repairs, w.rule)}


@app.post("/api/best")
def best(w: Work):
    out = best_rule(read_tables(w.tables.model_dump()), w.rule)
    return out | {"rule_text": rule_text(Rule(**out["rule"]))}


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
