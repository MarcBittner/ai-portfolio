"""HTTP face. The bid file and the plan arrive with each request; nothing is kept."""
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field

from . import engine, page
from .bid import CLIENT, Bid, BidError, Strict, parse


class BodyLimit:
    """Stops reading a request once it is too large, so that one visitor cannot use up the memory of all."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in ("POST", "PUT", "PATCH"):
            return await self.inner(scope, receive, send)
        parts, size, more = [], 0, True
        while more:
            m = await receive()
            if m["type"] == "http.disconnect":
                return None
            parts.append(m.get("body", b""))
            size += len(parts[-1])
            more = m.get("more_body", False)
            if size > MAX_BODY:
                r = JSONResponse({"problems": ["This is too much to read. A bid file may have 60,000 characters"]}, 413,
                                 {"Cache-Control": "no-store", "Connection": "close"})
                return await r(scope, receive, send)
        whole = [{"type": "http.request", "body": b"".join(parts), "more_body": False}]

        async def replay():
            return whole.pop() if whole else await receive()
        return await self.inner(scope, replay, send)


app = FastAPI(title="Data and AI bid desk")
SAMPLES = Path(__file__).parent / "samples"
ORDER = ["claims", "forecast"]
MAX_BODY = 500_000


class PlanIn(Strict):
    design: str | None = Field(None, max_length=80)
    people: dict[str, int] = Field(default_factory=dict, max_length=8)
    cut: list[str] = Field(default_factory=list, max_length=25)
    price: float | None = Field(None, ge=1, le=1e9)
    deadline_weeks: float | None = Field(None, ge=1, le=300)
    known: dict[str, int] = Field(default_factory=dict, max_length=8)
    chances: dict[str, list[float]] = Field(default_factory=dict, max_length=8)


class BidIn(Strict):
    file: str = Field(max_length=60_000)
    plan: PlanIn = PlanIn()


class DeskIn(BidIn):
    case: list[int] | None = Field(None, max_length=8)


class PageIn(BidIn):
    lang: Literal["en", "fr"] = "en"


class CheckIn(PageIn):
    text: str = Field(max_length=6000)


@app.exception_handler(BidError)
def bid_error(_: Request, e: BidError):
    more = len(e.problems) - 10
    return JSONResponse({"problems": e.problems[:10] + ([f"and {more} more"] if more > 0 else [])}, 422)


@app.exception_handler(RequestValidationError)
def field_error(_: Request, e: RequestValidationError):
    return JSONResponse({"problems": [
        f"{str(x['loc'][-1]).replace('_', ' ')}: {x['msg'][0].lower()}{x['msg'][1:]}" for x in e.errors()[:10]]}, 422)


@app.middleware("http")
async def no_store(request: Request, call_next):
    r = await call_next(request)
    if not request.url.path.startswith("/assets/"):
        r.headers["Cache-Control"] = "no-store"
    return r


app.add_middleware(BodyLimit)


def _open(body: BidIn) -> tuple[Bid, engine.Plan]:
    bid = parse(body.file)
    return bid, engine.Plan.of(bid, **body.plan.model_dump())


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/samples")
def samples():
    out = []
    for name in ORDER:
        file = (SAMPLES / f"{name}.yaml").read_text()
        bid = parse(file)
        out.append({"id": name, "title": bid.title, "title_fr": bid.title_fr, "file": file})
    return out


@app.post("/api/desk")
def desk(body: DeskIn):
    bid, plan = _open(body)
    w = engine.weigh(bid, plan)
    share = engine.shares(bid, plan)
    likely = max(w.rows, key=lambda r: r[0])
    shown = next((r for r in w.rows if list(r[1].answers) == body.case), likely)
    p, case, ok = shown
    dots: dict[tuple, list] = {}
    for q, o, good in w.rows:
        d = dots.setdefault((round(o.weeks, 3), round(o.cost), good), [0.0, o.answers, 0.0])
        d[0] += q
        if q > d[2]:
            d[1], d[2] = o.answers, q
    mean_cost, mean_weeks = engine._middle(w)
    return {
        "bid": bid.model_dump(), "plan": {
            "design": plan.design, "people": dict(plan.people), "cut": plan.cut, "price": plan.price,
            "deadline_weeks": plan.deadline_weeks, "known": dict(plan.known)},
        "shares": share, "allowed_cost": plan.price * (1 - bid.least_margin / 100),
        "holds": w.holds, "on_time": w.on_time, "on_budget": w.on_budget, "possible": w.possible,
        "overrun": w.overrun, "cases": w.cases, "mean_cost": mean_cost, "mean_weeks": mean_weeks,
        "advice": engine.advise(bid, plan, w), "questions": engine.questions(bid, plan, w),
        "levers": engine.levers(bid, plan, w),
        "dots": [{"weeks": k[0], "cost": k[1], "ok": k[2], "chance": v[0], "answers": v[1]} for k, v in dots.items()],
        "case": {"answers": case.answers, "likely": shown is likely, "chance": p, "ok": ok, "possible": case.possible,
                 "weeks": case.weeks, "cost": case.cost, "waiting": case.waiting,
                 "tasks": [{"task": t, "role": bid.tasks[t].role, "start": s, "end": e}
                           for t, (s, e) in case.spans.items() if e > s]},
        "client": CLIENT, "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/page")
def write_page(body: PageIn):
    bid, plan = _open(body)
    return page.write(page.facts(bid, plan, engine.advise(bid, plan), body.lang), body.lang)


@app.post("/api/page/check")
def check_page(body: CheckIn):
    bid, plan = _open(body)
    return {"checks": page.check(body.text, page.facts(bid, plan, engine.advise(bid, plan), body.lang), body.lang)}


_dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web/dist"))
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True))
