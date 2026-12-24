import os
import threading
from pathlib import Path

import yaml
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from . import advice, note, trust
from .model import Plan

HERE = Path(__file__).parent
MAX_BODY = 200_000
app = FastAPI(title="Red-team build order desk")
_one_search = threading.Lock()


class PlanIn(BaseModel):
    plan: Plan
    order: list[str] | None = Field(default=None, max_length=8)
    compare: list[str] | None = Field(default=None, max_length=8)

    def check(self) -> "PlanIn":
        known = {b.id for b in self.plan.builds}
        for order in (self.order, self.compare):
            if order is not None and (len(set(order)) != len(order) or not set(order) <= known):
                raise ValueError("The order names a build twice or one that is not in the plan")
        return self


class TextIn(BaseModel):
    text: str
    severe_from: int = Field(default=3, ge=1, le=4)


class NoAliases(yaml.SafeLoader):
    """A few anchors can unfold into gigabytes, so a plan file may not use them."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.events.AliasEvent):
            raise ValueError("Aliases (*name) are not allowed in a plan file")
        return super().compose_node(parent, index)


def plain(errors: list) -> str:
    e = errors[0]
    where = " > ".join(str(p + 1) if isinstance(p, int) else str(p) for p in e["loc"] if p not in ("body", "plan"))
    more = f" ({len(errors) - 1} more)" if len(errors) > 1 else ""
    return (f"{where}: " if where else "") + e["msg"].removeprefix("Value error, ") + more


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, e: RequestValidationError):
    return JSONResponse({"error": plain(e.errors())}, 422)


@app.exception_handler(ValueError)
async def bad_value(_: Request, e: ValueError):
    return JSONResponse({"error": plain(e.errors()) if isinstance(e, ValidationError) else str(e)}, 422)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"error": "Send the length of the request"}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"error": "At most 200 KB can be read at once"}, 413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    plan = Plan.model_validate(yaml.safe_load((HERE / "sample.yaml").read_text()))
    return {"plan": plan.model_dump(), "order": [b.id for b in plan.builds], "csv": (HERE / "sample.csv").read_text()}


@app.post("/api/plan")
def make_plan(body: PlanIn):
    body.check()
    with _one_search:
        return advice.describe(body.plan, body.order, body.compare)


@app.post("/api/levers")
def levers(body: PlanIn):
    with _one_search:
        return {"levers": advice.levers(body.plan)}


@app.post("/api/grader")
def grader(body: TextIn):
    return trust.read_csv(body.text, body.severe_from)


@app.post("/api/yaml")
def to_yaml(body: PlanIn):
    return {"text": yaml.safe_dump(body.plan.model_dump(), sort_keys=False, allow_unicode=True)}


@app.post("/api/parse")
def parse(body: TextIn):
    try:
        raw = yaml.load(body.text, Loader=NoAliases)
    except (yaml.YAMLError, RecursionError) as e:
        mark = getattr(e, "problem_mark", None)
        raise ValueError("This is not valid YAML" + (f" (line {mark.line + 1})" if mark else "")) from e
    if isinstance(raw, dict):
        return {"plan": Plan.model_validate(raw).model_dump()}
    raise ValueError("A plan file starts with weeks, pools, engineers, engagements and builds")


@app.post("/api/note")
def monday_note(body: PlanIn):
    body.check()
    with _one_search:
        d = advice.describe(body.plan, body.order)
    return note.write(d)


WEB = Path(os.environ.get("WEB_DIST", HERE.parents[1] / "web" / "dist"))
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
