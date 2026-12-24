"""HTTP layer. The server keeps nothing: every request carries its own designs."""
import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from . import catalogue as cat
from . import draft as drafting
from . import flow, plan, record, replay, roadmap
from .design import DesignError, edit, parse

app = FastAPI(title="Ad agent design review")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
SAMPLES = [p.read_text() for p in sorted((Path(__file__).parent / "samples").glob("*.yaml"))]
MAX_BODY = 500_000
SECONDS = 2


class Settings(BaseModel):
    built: list[str] = Field(default=[], max_length=20)
    weeks: dict[str, float] = {}

    @field_validator("built")
    @classmethod
    def known(cls, v):
        for x in v:
            if x not in cat.CONTROLS:
                raise ValueError(f"There is no control {x[:40]}.")
        return v

    @field_validator("weeks")
    @classmethod
    def sensible(cls, v):
        for k, x in v.items():
            if k not in cat.CONTROLS or not 0 <= x <= 104:
                raise ValueError("Weeks must name a control and lie between 0 and 104.")
        return v


class OneDesign(Settings):
    text: str


class Placement(BaseModel):
    at: str
    use: str


class Edit(BaseModel):
    text: str
    add: list[Placement] = Field(default=[], max_length=60)
    remove: list[Placement] = Field(default=[], max_length=60)
    limits: dict[str, float] | None = None
    value_per_month: float | None = Field(default=None, ge=0, le=1e10)


class Roadmap(Settings):
    designs: list[str] = Field(min_length=1, max_length=12)
    horizon: float = Field(default=52, ge=1, le=156)


class Notes(BaseModel):
    notes: str = Field(min_length=1, max_length=6000)


@app.middleware("http")
async def limits(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if not size.isdigit() or int(size) > MAX_BODY or (request.method == "POST" and "content-length" not in request.headers):
        return JSONResponse({"problems": ["The request is too large."]}, 413)
    response = await call_next(request)
    if not request.url.path.startswith("/assets/"):
        response.headers["cache-control"] = "no-cache"
    return response


@app.exception_handler(DesignError)
def bad_design(_: Request, e: DesignError):
    return JSONResponse({"problems": e.problems}, 422)


@app.exception_handler(plan.TooLarge)
def too_large(_: Request, e: plan.TooLarge):
    return JSONResponse({"problems": [str(e)]}, 422)


@app.exception_handler(RequestValidationError)
def bad_request(_: Request, e: RequestValidationError):
    words = [f"{'.'.join(str(x) for x in err['loc'][1:]) or 'Request'}: {err['msg'].removeprefix('Value error, ')}" for err in e.errors()]
    return JSONResponse({"problems": words[:8]}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/start")
def start() -> dict:
    return {"designs": SAMPLES, "notes": drafting.SAMPLE_NOTES,
            "controls": {k: {"title": c.title, "does": c.does, "leaves": c.leaves, "weeks": c.weeks} for k, c in cat.CONTROLS.items()},
            "figures": {"week_usd": cat.WEEK_USD, "reviewer_usd_hour": cat.REVIEWER_USD_HOUR,
                        "review_minutes": cat.REVIEW_MINUTES, "attach_weeks": cat.ATTACH_WEEKS,
                        "models": [{"name": k, "usd_in": i, "usd_out": o, "ms": ms} for k, (i, o, ms) in cat.MODEL_SIZES.items()],
                        "pinned_price": cat.PINNED_PRICE, "pinned_ms": cat.PINNED_MS}}


@app.post("/api/review")
def review(body: OneDesign) -> dict:
    d = parse(body.text)
    found = flow.findings(d, d.placed)
    beyond = flow.over(d, d.placed)
    with plan.time_limit(SECONDS):
        advice = plan.advise(d, frozenset(body.built), body.weeks)
    return {
        "name": d.name, "goal": d.goal, "asks": d.asks, "data_region": d.data_region, "runs_per_day": d.runs_per_day,
        "state": "blocked" if found else "over" if beyond else "ready",
        "steps": [{"id": s.id, "kind": s.kind, "what": s.what, "title": s.title, "from": s.sources, "known": s.known,
                   "fallback": s.fallback, "ms": flow.step_ms(d, s, d.placed), "must_have": s.must_have,
                   "outside_text": s.kind == "read" and any(not flow.trusted(d, w) for w in flow.reading(d, s, frozenset())[1])}
                  for s in d.steps.values()],
        "findings": [vars(f) | {"rule_title": flow.RULES[f.rule]} for f in found],
        "metrics": vars(flow.metrics(d, d.placed)), "limits": d.limits, "over": beyond,
        "placed": [{"at": a, "use": u} for a, u in plan.in_order(d, d.placed)], "weak": d.weak, "ignored": d.ignored,
        "unknown": d.unknown, "assumed": d.assumed,
        "advice": advice,
    }


@app.post("/api/replay")
def run_replay(body: OneDesign) -> dict:
    d = parse(body.text)
    return replay.run(d, d.placed)


@app.post("/api/edit")
def change(body: Edit) -> dict:
    d = parse(body.text)
    gone = {(p.at, p.use) for p in body.remove}
    now = [(c["at"], c["use"]) for c in (*({"at": a, "use": u} for a, u in sorted(d.placed)), *d.weak, *d.ignored)]
    controls = [p for p in dict.fromkeys([*now, *((p.at, p.use) for p in body.add)]) if p not in gone]
    return {"text": edit(body.text, controls if body.add or body.remove else None, body.limits,
                         body.value_per_month)}


@app.post("/api/record", response_class=PlainTextResponse)
def decision_record(body: OneDesign) -> str:
    with plan.time_limit(SECONDS):
        return record.markdown(parse(body.text), frozenset(body.built), body.weeks)


@lru_cache(maxsize=64)
def _rates(text: str) -> dict:
    return roadmap.live_rates(parse(text))


@app.post("/api/roadmap")
def build_order(body: Roadmap) -> dict:
    designs = [parse(t) for t in body.designs]
    with plan.time_limit(SECONDS):
        table = [_rates(t) for t in body.designs]
    return roadmap.build(designs, body.weeks, frozenset(body.built), body.horizon, table)


@app.post("/api/draft")
def draft_design(body: Notes, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0][:64]
    return drafting.draft(body.notes, visitor)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
