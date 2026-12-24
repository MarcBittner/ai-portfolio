import os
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
LABELS = {"scope": "scenarios", "due": "due week", "start": "start week", "severe_checked": "severe cases checked",
          "missed": "missed by the grader", "bar": "highest miss rate allowed", "hours_per_case": "hours per extra case",
          "evidence": "grader check", "pools": "hours per week", "from_week": "joining week"}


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


def place(loc: tuple, raw) -> str:
    """Names the report or build an error belongs to, as the page does, in place of its number in the file."""
    out: list[str] = []
    for p in loc:
        try:
            raw = raw[p]
        except (LookupError, TypeError):
            raw = None
        name = raw.get("name") or raw.get("id") if isinstance(raw, dict) else None
        if isinstance(p, int):
            out[-1:] = [str(name)[:70] if name else f"{out[-1] if out else 'row'} {p + 1}"]
        elif p not in ("body", "plan"):
            out.append(LABELS.get(p, str(p)))
    return ", ".join(out)


def plain(errors: list, raw=None) -> str:
    e = errors[0]
    where = place(e["loc"], raw)
    text = e["msg"].removeprefix("Value error, ")
    if e["type"] in ("int_from_float", "int_parsing", "int_type"):
        text = "must be a whole number"
    text = text.replace("Input should be", "must be").replace("greater than or equal to", "at least")
    text = text.replace("less than or equal to", "at most").replace("Field required", "is missing")
    text = text.replace("Extra inputs are not permitted", "is not a field of a plan")
    more = f" ({len(errors) - 1} more)" if len(errors) > 1 else ""
    return (f"{where}: " if where else "") + text + more


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, e: RequestValidationError):
    return JSONResponse({"error": plain(e.errors(), {"body": e.body})}, 422)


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
    return advice.describe(body.plan, body.order, body.compare)


@app.post("/api/levers")
def levers(body: PlanIn):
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
    except ValueError as e:
        raise ValueError(str(e) if "Aliases" in str(e) else "This is not valid YAML") from e
    if isinstance(raw, dict):
        try:
            return {"plan": Plan.model_validate(raw).model_dump()}
        except ValidationError as e:
            raise ValueError(plain(e.errors(), raw)) from e
    raise ValueError("A plan file starts with weeks, pools, engineers, engagements and builds")


@app.post("/api/note")
def monday_note(body: PlanIn):
    body.check()
    return note.write(advice.describe(body.plan, body.order))


WEB = Path(os.environ.get("WEB_DIST", HERE.parents[1] / "web" / "dist"))
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
