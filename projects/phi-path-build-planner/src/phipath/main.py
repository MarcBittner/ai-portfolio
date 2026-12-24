import os
import re
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from . import note as notes
from .fixes import DEFAULT_COSTS, FIXES, FOR_RULE, HOME, OWN, SHARED, apply_fixes
from .model import MAX_TEXT, Design, DesignError, parse_design
from .plan import MAX_WEEKS, Project, make_plan
from .sample import SAMPLE_WEEKS, sample_designs
from .trace import RULES, Finding, Trace, basis, check, unknown_fields

MAX_PROJECTS = 12
MAX_BODY = 1_000_000

app = FastAPI(title="PHI path build planner")


class Cost(BaseModel):
    build: float = Field(ge=0, le=MAX_WEEKS, multiple_of=0.5)
    adopt: float = Field(ge=0, le=MAX_WEEKS, multiple_of=0.5)


class Item(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    text: str = Field(max_length=MAX_TEXT)
    choice: Literal["plan", "must", "hold"] = "plan"


class State(BaseModel):
    weeks: float = Field(ge=0, le=MAX_WEEKS, multiple_of=0.5)
    costs: dict[str, Cost]
    projects: list[Item] = Field(min_length=1, max_length=MAX_PROJECTS)

    @field_validator("costs")
    @classmethod
    def every_fix_has_a_cost(cls, v):
        if set(v) != set(FIXES):
            raise ValueError("every safeguard needs its weeks")
        return v


class Try(BaseModel):
    text: str = Field(max_length=MAX_TEXT)
    fixes: list[str] = Field(max_length=len(FIXES))


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request must state its length."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is more text than this page takes."}, 413)
    response = await call_next(request)
    fixed = request.url.path.startswith("/assets/") and response.status_code == 200
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if fixed else "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def plain_words(_, e: RequestValidationError):
    first = e.errors()[0]
    place = ", ".join(str(x + 1 if isinstance(x, int) else x) for x in first["loc"][1:] if first["type"] != "json_invalid")
    message = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"detail": f"{place}: {message}" if place else message}, 422)


def show_finding(f: Finding, d: Design) -> dict:
    return {"rule": f.rule, "at": f.at, "title": RULES[f.rule][0], "basis": basis(f.rule, d), "text": f.text, "path": f.path,
            "label_wrong": f.label_wrong}


def show(d: Design) -> dict:
    t = Trace(d)
    return {
        "name": d.name, "clients": d.clients, "data_stays_in": d.data_stays_in, "hours": d.hours_returned_per_week,
        "components": [{**c.model_dump(), "holds_now": c.id in t.came_by} for c in d.components],
        "flows": [{**t.hop(f), "approval": f.approval, "smallest_group": f.smallest_group, "team_says": f.team_says}
                  for f in d.flows],
        "findings": [show_finding(f, d) for f in check(d)], "unknown_fields": unknown_fields(d)}


def worth_trying(d: Design) -> list[str]:
    rules = {f.rule for f in check(d)}
    ids = {x for r in rules for x in FOR_RULE.get(r, ())}
    if "left_country" in rules or (rules and d.data_stays_in != [HOME]):
        ids |= {"gateway", "second_country", "own_country"}
    return [f for f in FIXES if f in ids]


def read_all(state: State) -> tuple[list[dict], list[Project]]:
    shown, projects, names = [], [], set()
    for item in state.projects:
        try:
            d = parse_design(item.text)
            if d.name in names:
                raise DesignError(f"There is already a project named '{d.name}'. Change the name.")
        except DesignError as e:
            shown.append({"id": item.id, "error": str(e)})
            continue
        names.add(d.name)
        shown.append({"id": item.id, "error": "", **show(d), "options": worth_trying(d)})
        projects.append(Project(id=item.id, design=d, choice=item.choice))
    return shown, projects


def plan_of(state: State, projects: list[Project]) -> dict:
    return make_plan(projects, state.weeks, {k: v.model_dump() for k, v in state.costs.items()})


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {"weeks": SAMPLE_WEEKS, "costs": DEFAULT_COSTS,
            "projects": [{"id": f"s{i}", "text": t, "choice": "plan"} for i, t in enumerate(sample_designs(), 1)],
            "fixes": [{"id": k, "name": n, "what": w, "shared": k in SHARED} for k, (n, w) in (SHARED | OWN).items()]}


@app.post("/api/plan")
def plan(state: State):
    shown, projects = read_all(state)
    return {"designs": shown, "plan": plan_of(state, projects) if projects else None}


@app.post("/api/try")
def try_fixes(body: Try):
    if unknown := set(body.fixes) - set(FIXES):
        raise HTTPException(422, f"There is no safeguard '{min(unknown)[:40]}'.")
    try:
        d = parse_design(body.text)
    except DesignError as e:
        raise HTTPException(422, str(e)) from None
    changed = apply_fixes(d, set(body.fixes))
    before, after = check(d), check(changed)
    old, new = {f.key for f in before}, {f.key for f in after}
    return {"design": show(changed), "closed": [show_finding(f, d) for f in before if f.key not in new],
            "opened": [show_finding(f, d) for f in after if f.key not in old],
            "left": [show_finding(f, d) for f in after if f.key in old]}


@app.post("/api/note")
def note(state: State, x_visitor_id: str = Header(default="")):
    shown, projects = read_all(state)
    if bad := next((d["error"] for d in shown if d["error"]), ""):
        raise HTTPException(422, f"Correct or remove the unreadable design first. {bad}")
    return notes.write(plan_of(state, projects),
                       visitor=x_visitor_id if re.fullmatch(r"[\w-]{1,60}", x_visitor_id) else "")


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
