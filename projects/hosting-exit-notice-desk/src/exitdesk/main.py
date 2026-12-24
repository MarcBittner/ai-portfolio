import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ValidationError

from .csvio import ImportProblem, environments_csv, finished_csv, read_environments, read_finished
from .decision import decide, improve
from .model import Plan
from .sample import SAMPLE

MAX_BODY = 200_000
app = FastAPI(title="Hosting exit notice desk")
# One worker of its own: plans take turns on one small processor, and the pages and /health do not wait behind them.
turns = ThreadPoolExecutor(1)

LABEL = {
    "as_of": "Plan date", "notice_due": "Notice must arrive by", "term_end": "Term ends", "monthly_fee": "Monthly fee",
    "renewal_months": "Renews by itself for, months", "renewal_uplift_pct": "Price rise on renewal",
    "extension_months": "Extension on offer, months", "extension_premium_pct": "Extension premium",
    "holdover_pct": "Holdover rate", "holdover_max_months": "Longest holdover allowed, months",
    "baseline_monthly": "AWS bill today", "spent_to_date": "Spent in year 1 so far",
    "build_share_pct": "AWS cost while building", "dark_tolerance_pct": "Clients may go dark in, of 100 runs",
    "cutovers_per_weekend": "Cutovers in one weekend", "lead_weeks": "Contractor arrives after, weeks",
    "us_weekly": "US contractor, $ a week", "india_weekly": "India contractor, $ a week",
    "run_us": "US on run duty", "run_india": "India on run duty", "us": "US", "india": "India",
    "devops": "DevOps", "cloud": "Cloud", "systems": "Systems", "environments": "Clients to move",
    "finished": "Finished moves", "work": "Other work", "years": "AWS commitment year", "aws_monthly": "aws_monthly",
    "bake_weeks": "bake_weeks", "freeze_credit": "freeze_credit",
}
SECTIONS = ("hosting", "aws", "contractors", "team", "plan")


class BodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        body = b""
        more = True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > MAX_BODY:
                answer = JSONResponse({"errors": ["That is more than 200 KB. Send only the plan."]}, 413)
                return await answer(scope, receive, send)
        given = False

        async def replay():
            nonlocal given
            if given:
                return await receive()
            given = True
            return {"type": "http.request", "body": body, "more_body": False}

        return await self.app(scope, replay, send)


app.add_middleware(BodyLimit)


def sentences(problem: ValidationError | RequestValidationError, body) -> list[str]:
    out = []
    for error in problem.errors()[:20]:
        path = [p for p in error["loc"] if p not in ("body", "function-after")]
        node, names = body, []
        for part in path:
            try:
                node = node[part]
            except (KeyError, IndexError, TypeError):
                node = None
            if isinstance(part, int):
                named = isinstance(node, dict) and node.get("name")
                names[-1:] = [str(named) if named else f"{names[-1] if names else 'item'} {part + 1}"]
            elif part not in SECTIONS:
                names.append(LABEL.get(part, str(part).replace("_", " ")))
        text = error["msg"].removeprefix("Value error, ").replace("Input should be", "must be", 1)
        out.append(f"{', '.join(map(str, names))}: {text}" if names else text[0].upper() + text[1:])
    return out


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, problem: RequestValidationError):
    # A lone surrogate is legal in JSON and cannot be written back as UTF-8.
    said = [s.encode("utf-8", "replace").decode() for s in sentences(problem, problem.body)]
    return JSONResponse({"errors": said}, 422)


class ImportRequest(BaseModel):
    plan: Plan
    environments_csv: str | None = None
    finished_csv: str | None = None


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return SAMPLE


@cache
def sample_answer():
    return decide(Plan.model_validate(SAMPLE))


def answer(plan: Plan) -> dict:
    return sample_answer() if plan == Plan.model_validate(SAMPLE) else decide(plan)


@app.post("/api/decide")
async def post_decide(plan: Plan):
    return await asyncio.get_running_loop().run_in_executor(turns, answer, plan)


@app.post("/api/improve")
async def post_improve(plan: Plan):
    return await asyncio.get_running_loop().run_in_executor(turns, improve, plan)


@app.post("/api/export")
def post_export(plan: Plan):
    return {"environments_csv": environments_csv(plan), "finished_csv": finished_csv(plan)}


@app.post("/api/import")
def post_import(request: ImportRequest):
    raw = request.plan.model_dump()
    try:
        if request.environments_csv is not None:
            # The list has no column for a freeze the client agreed to lift, so that is carried over by name.
            lifted = {e.name for e in request.plan.environments if e.freeze_lifted}
            raw["environments"] = [{**e, "freeze_lifted": e["name"] in lifted}
                                   for e in read_environments(request.environments_csv)]
        if request.finished_csv is not None:
            raw["finished"] = read_finished(request.finished_csv)
        return Plan.model_validate(raw)
    except ImportProblem as problem:
        return JSONResponse({"errors": problem.errors}, 422)
    except ValidationError as problem:
        return JSONResponse({"errors": sentences(problem, raw)}, 422)


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
