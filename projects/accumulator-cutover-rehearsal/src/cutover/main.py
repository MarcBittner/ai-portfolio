"""HTTP API. Each request carries the whole plan, so nothing is lost when the server sleeps and visitors cannot meet."""
import os
import threading
from collections import Counter
from contextlib import asynccontextmanager
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import owncsv
from .judge import CAUSES, HOLD, as_dict, day_name, judge, runbook
from .run import DAY, DAYS, NEW_CAUSES, Plan, World, mismatches, play, run
from .sample import DRAFT, world
from .stores import family

MAX_BODY = 800_000


@asynccontextmanager
async def warm(_: FastAPI):
    # the first visitor wakes the server; the draft is worked out while the page loads
    threading.Thread(target=lambda: one_at_a_time(lambda: sample_report(DRAFT)), daemon=True).start()
    yield


app = FastAPI(title="Accumulator cutover rehearsal", docs_url="/docs", redoc_url=None, lifespan=warm)
# one at a time: two would only share the processor, and the second visitor with the same plan finds the first one's result
BUSY = threading.Lock()


@app.middleware("http")
async def size_limit(request: Request, call_next):
    length = request.headers.get("content-length", "")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY):
        return JSONResponse({"error": "That is too large. At most 800 KB fit."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = ".".join(str(x) for x in first["loc"] if x not in ("body", "plan"))
    return JSONResponse({"error": f"{where or 'Request'}: {first['msg']}"}, 422)


@app.exception_handler(HTTPException)
async def refused(_: Request, e: HTTPException):
    return JSONResponse({"error": e.detail}, e.status_code)


class PlanIn(BaseModel):
    dual: int = Field(ge=1, le=DAYS)
    copy_: int = Field(ge=1, le=DAYS, alias="copy")
    source: Literal["claims", "balances"]
    rate: int = Field(ge=10, le=5000)
    dies: bool
    first: int = Field(ge=1, le=DAYS)
    share: int = Field(ge=1, le=99)
    all: int = Field(ge=1, le=DAYS)
    stop: int | None = Field(ge=1, le=DAYS)
    back: int | None = Field(ge=1, le=DAYS)
    key: Literal["none", "number", "version"]


class RunIn(BaseModel):
    plan: PlanIn | None = None  # none: the draft
    claims: str | None = Field(None, max_length=600_000)


class MemberIn(RunIn):
    member: str = Field(max_length=20)


def plan_of(q: RunIn) -> Plan:
    if q.plan is None:
        return DRAFT
    p = Plan(**q.plan.model_dump(by_alias=True))
    if p.first > p.all:
        raise HTTPException(422, "The first group must move before everyone, or on the same day.")
    if p.back is not None and p.back < p.first:
        raise HTTPException(422, "Going back comes after the first group has moved.")
    return p


def world_of(q: RunIn) -> World:
    if q.claims is None:
        return world()
    try:
        return owncsv.parse(q.claims)
    except owncsv.BadClaims as e:
        raise HTTPException(422, str(e)) from e


def report(p: Plan, w: World) -> dict:
    j = judge(p, w)
    r = j.result
    stay = Plan(**as_dict(p) | {"first": DAYS + 1, "all": DAYS + 1, "stop": None, "back": None})
    today = run(stay, w, daily=False)
    by_day: dict[int, Counter] = {d: Counter() for d in range(1, DAYS + 1)}
    for x in r.wrong:
        by_day[x.t // DAY + 1]["move" if x.cause in (*NEW_CAUSES, "stopped") else "old"] += 1
    files = {t // DAY + 1: k for t, k in w.kinds if k in ("pharmacy", "resent")}
    worst: dict[str, dict] = {}
    for x in r.wrong:
        m = worst.setdefault(x.member, {"member": x.member, "answers": 0, "cause": x.cause, "by": x.by, "said": x.said, "right": x.right})
        m["answers"] += 1
        if max(abs(a - b) for a, b in zip(x.said, x.right, strict=True)) > max(
                abs(a - b) for a, b in zip(m["said"], m["right"], strict=True)):
            m |= {"cause": x.cause, "by": x.by, "said": x.said, "right": x.right}
    people = sorted(worst.values(), key=lambda m: (m["cause"] not in (*NEW_CAUSES, "stopped"), -m["answers"], m["member"]))
    return {
        "plan": as_dict(p), "verdict": {k: getattr(j, k) for k in ("kind", "title", "text", "fix", "fix_label", "before", "after")},
        "answers": {"old": r.answers["old"], "new": r.answers["new"]},
        "wrong": {"move": sum(r.causes[c] for c in (*NEW_CAUSES, "stopped")), "old": sum(r.causes[c] for c in ("resent", "year", "limit"))},
        "today": {"answers": sum(today.answers.values()), "wrong": len(today.wrong)},
        "causes": [{"id": c, "text": CAUSES[c], "answers": r.causes[c], "move": c in (*NEW_CAUSES, "stopped")} for c in CAUSES if r.causes[c]],
        "days": [{"day": d, "name": day_name(d), "move": c["move"], "old": c["old"], "asked": r.lookups[d], "file": files.get(d),
                  "differ": r.differ.get(d)} for d, c in by_day.items()],
        "ready": r.ready // DAY + 1 if r.ready is not None else None, "copied": r.copied, "hold": HOLD,
        "people": people[:200], "people_total": len(people),
        "changes": [{"member": c.member, "old": c.old, "new": c.new, "right": c.right} for c in r.changes[:500]],
        "changes_total": len(r.changes), "members": len(w.members), "claims": len(w.history), "live": len(w.kinds),
        "runbook": runbook(p, w, j),
    }


@lru_cache(64)
def sample_report(p: Plan) -> dict:
    return report(p, world())


def one_at_a_time(work):
    if not BUSY.acquire(timeout=20):
        raise HTTPException(409, "Many rehearsals are running. Try again in a moment.")
    try:
        return work()
    finally:
        BUSY.release()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/run")
def run_plan(q: RunIn):
    p = plan_of(q)
    if q.claims is None:
        return one_at_a_time(lambda: sample_report(p))
    w = world_of(q)
    return one_at_a_time(lambda: report(p, w))


def clock(t: int) -> str:
    return f"{day_name(t // DAY + 1)} {t % DAY // 60:02d}:{t % 60:02d}"


@app.post("/api/member")
def member(q: MemberIn):
    """Every message for one family, and what both services and the claims say after it."""
    p, w = plan_of(q), world_of(q)
    if q.member not in w.members:
        raise HTTPException(404, f"There is no member {q.member}")
    fam, lines = family(q.member), []

    def watch(e, old, new, truth):
        if family(e.member) == fam and (e.kind != "lookup" or e.member == q.member):
            lines.append({"t": e.t, "when": clock(e.t), "kind": e.kind, "claim": e.claim,
                          "version": e.version, "member": e.member, "year": e.year, "ded": e.ded, "oop": e.oop,
                          "old": old.left(q.member), "new": new.left(q.member), "right": truth.left(q.member), "row": old.row(fam)})

    def work():
        old, truth = w.start
        begin = {"old": old.left(q.member), "right": truth.left(q.member), "row": old.row(fam)}
        r, _, new, truth_after = play(p, w, watch)
        said = {(x.t, x.member): x.by for x in r.wrong}
        for line in lines:
            line["wrong"] = said.get((line["t"], line["member"])) if line["kind"] == "lookup" else None
        # copied balances hold no claims to compare
        ledger = [{"claim": e.claim, "version": e.version, "member": e.member, "when": clock(e.t) if e.t >= 0 else "",
                   "right": (e.ded, e.oop), "has": has}
                  for e, has in mismatches(fam, new, truth_after)] if p.source == "claims" else []
        return {"member": q.member, "family": w.families[fam], "begin": begin, "lines": lines[:200], "total": len(lines),
                "ledger": ledger[:20]}

    return one_at_a_time(work)


@app.get("/api/sample-claims")
def sample_claims():
    w = world()
    fams = ("F002", "F013", "F054", "F066", "F116")
    out = [",".join(owncsv.COLUMNS)]
    for e in [*w.history, *w.live]:
        if family(e.member) in fams:
            when = owncsv.DAY_ONE + timedelta(minutes=e.t)
            tail = ",," if e.kind == "lookup" else f"{e.year},{e.ded / 100:.2f},{e.oop / 100:.2f}"
            out.append(f"{when:%Y-%m-%d %H:%M},{e.kind},{e.claim},{e.version or ''},{e.member},{tail}")
    return Response("\n".join(out) + "\n", media_type="text/csv; charset=utf-8", headers={
        "Cache-Control": "private, no-store", "Content-Disposition": 'attachment; filename="claims.csv"'})


@app.api_route("/api/{path:path}", methods=["GET", "POST"], include_in_schema=False)
def no_such_call(path: str):
    raise HTTPException(404, f"There is no /api/{path}")


WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web/dist"))
if WEB.is_dir():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def page(path: str):
        return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})
