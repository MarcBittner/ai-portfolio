import os
import subprocess
import sys
import threading
import time
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, Field

from . import engine, policy, rules, workspaces
from .seed import TENANT
from .store import TOOLS, Store

app = FastAPI(title="Paused agent resume gate")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 200_000
MODEL_CALLS_PER_HOUR = 60
_workers = threading.BoundedSemaphore(4)
_model_calls: list[float] = []
_model_lock = threading.Lock()


def store(x_workspace: Annotated[str, Header()] = workspaces.SHARED):
    if not workspaces.valid(x_workspace):
        raise HTTPException(422, "The workspace id must be 32 hex characters")
    s = Store(workspaces.path_of(x_workspace))
    try:
        yield s
    finally:
        s.close()


S = Annotated[Store, Depends(store)]


@app.exception_handler(engine.Conflict)
def conflict(_: Request, e: engine.Conflict):
    return JSONResponse({"detail": str(e)}, 409)


@app.exception_handler(engine.Refused)
@app.exception_handler(policy.PolicyError)
def refused(_: Request, e: Exception):
    return JSONResponse({"detail": str(e)}, 422)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, e: RequestValidationError):
    # The default answer repeats the input, which fails for numbers JSON cannot write, such as 1e999.
    return JSONResponse({"detail": [{"loc": list(x["loc"]), "msg": x["msg"]} for x in e.errors()]}, 422)


@app.exception_handler(OverflowError)
def too_big(_: Request, __: OverflowError):
    return JSONResponse({"detail": "That number is too big"}, 422)


@app.middleware("http")
async def small_bodies_only(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Send a content-length"}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is more than this demo reads"}, 413)
    return await call_next(request)


def state(s: Store, run: int | None = None) -> dict:
    runs = [r["id"] for r in s.j.execute("SELECT id FROM run ORDER BY id")]
    run = run if run is not None else runs[-1]
    return {"sample": s.meta("sample"), "now": s.now, "runs": runs, "run": engine.view(s, run),
            "members": s.members(TENANT), "policy": s.policy(TENANT),
            "model_connected": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/state")
def get_state(s: S, run: int | None = None) -> dict:
    return state(s, run)


@app.post("/api/reset")
def reset(x_workspace: Annotated[str, Header()] = workspaces.SHARED) -> dict:
    if not workspaces.valid(x_workspace):
        raise HTTPException(422, "The workspace id must be 32 hex characters")
    workspaces.reset(x_workspace)
    s = Store(workspaces.path_of(x_workspace))
    try:
        return state(s)
    finally:
        s.close()


class NewRun(BaseModel):
    amenity: Literal["Pool", "Courts", "Gym floor"]
    first_day: date
    last_day: date
    members: list[Annotated[str, Field(min_length=1, max_length=20)]] = Field(max_length=60)


@app.post("/api/runs", status_code=201)
def new_run(s: S, body: NewRun) -> dict:
    if (body.last_day - body.first_day).days > 365:
        raise HTTPException(422, "A closure can last a year at most here")
    return state(s, engine.plan(s, TENANT, body.amenity, body.first_day.isoformat(), body.last_day.isoformat(),
                                [m.strip().upper() for m in body.members if m.strip()]))


class Seen(BaseModel):
    id: int
    digest: str = Field(max_length=64)


class Approvals(BaseModel):
    items: list[Seen] = Field(min_length=1, max_length=200)


@app.post("/api/runs/{run}/approve")
def approve(s: S, run: int, body: Approvals) -> dict:
    engine.approve(s, run, list({i.id: (i.id, i.digest) for i in body.items}.values()))
    return state(s, run)


@app.post("/api/runs/{run}/actions/{action}/reject")
def reject(s: S, run: int, action: int) -> dict:
    engine.reject(s, run, action)
    return state(s, run)


class Outcome(BaseModel):
    landed: bool


@app.post("/api/runs/{run}/actions/{action}/outcome")
def outcome(s: S, run: int, action: int, body: Outcome) -> dict:
    engine.answer(s, run, action, body.landed)
    return state(s, run)


@app.get("/api/runs/{run}/actions/{action}/evidence")
def evidence(s: S, run: int, action: int) -> dict:
    v = engine.view(s, run)
    a = next((a for a in v["actions"] if a["id"] == action), None)
    if not a or not a["sent_call"]:
        raise HTTPException(404, "No call has left for this action")
    return s.evidence(v["tenant"], a["sent_call"]["tool"], a["member"])


@app.get("/api/runs/{run}/plain-retry")
def plain_retry(s: S, run: int) -> dict:
    return engine.plain_retry(s, run)


class Kill(BaseModel):
    batch: int = Field(ge=1, le=20)
    landed: int = Field(ge=0, le=3)


class Resume(BaseModel):
    kill: Kill | None = None


@app.post("/api/runs/{run}/resume")
def resume(s: S, run: int, body: Resume) -> dict:
    """Work the run in a process of its own, so that killing it is a real SIGKILL."""
    if not any(a["approval"] for a in engine.view(s, run)["actions"]):
        raise engine.Conflict("Nothing in this run is approved yet")
    if not _workers.acquire(timeout=20):
        raise HTTPException(429, "All workers are busy. Try again in a moment")
    try:
        token = engine.take_lease(s, run)
        s.log(run, "Platform", "Worker started")
        args = [sys.executable, "-m", "resumegate.worker", str(s.path), str(run), token]
        if body.kill:
            args += [str(body.kill.batch), str(body.kill.landed)]
        env = {"PYTHONPATH": str(Path(__file__).parents[1]), "PATH": os.environ.get("PATH", "")}
        try:
            code = subprocess.run(args, env=env, timeout=15, check=False).returncode
        except subprocess.TimeoutExpired:
            code = -9
        if code:
            engine.drop_lease(s, run, token)
            s.log(run, "Platform", f"Worker lost, exit code {code}. Receipts of its last batch were not saved")
        else:
            s.log(run, "Platform", "Worker finished. Nothing is left that it may do alone")
    finally:
        _workers.release()
    return state(s, run) | {"exit_code": code}


class MemberEdit(BaseModel):
    dues_cents: int = Field(ge=0, le=1_000_000)
    pays: Literal["autopay", "till"]
    status: Literal["active", "paused", "cancelled"]
    desk_credit: Literal["", "Pool", "Courts", "Gym floor"]


@app.post("/api/members/{member}")
def edit_member(s: S, member: str, body: MemberEdit, run: int | None = None) -> dict:
    s.save_member(TENANT, member, **body.model_dump())
    return state(s, run)


class PolicyEdit(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


def _ask():
    ask = policy.gateway()
    if ask is None:
        return None
    with _model_lock:
        now = time.monotonic()
        _model_calls[:] = [t for t in _model_calls if now - t < 3600]
        if len(_model_calls) >= MODEL_CALLS_PER_HOUR:
            def spent(_):
                raise RuntimeError("hourly limit")
            return spent
        _model_calls.append(now)
    return ask


@app.post("/api/policy")
def edit_policy(s: S, body: PolicyEdit, run: int | None = None) -> dict:
    s.save_policy(TENANT, body.text, policy.read(body.text, _ask()))
    return state(s, run)


class Advance(BaseModel):
    minutes: int = Field(ge=1, le=7 * 24 * 60)


@app.post("/api/clock")
def clock(s: S, body: Advance, run: int | None = None) -> dict:
    if datetime.fromisoformat(s.now).year > 2030:
        raise HTTPException(409, "The sample clock has run far enough. Reset the sample data")
    s.advance(body.minutes)
    return state(s, run)


# Check your own run

def _naive(s: str) -> str:
    try:
        t = datetime.fromisoformat(s)
    except ValueError:
        raise ValueError("write times like 2026-05-14T17:05") from None
    if not 2000 <= t.year <= 2100:
        raise ValueError("use a year between 2000 and 2100")
    if t.tzinfo:
        raise ValueError("leave out the time zone and use one zone for every time")
    return s


Time = Annotated[str, AfterValidator(_naive)]
Hours = Annotated[float, Field(ge=0, le=100_000)]


class JTool(BaseModel, extra="forbid"):
    dedupes_by_key: bool = False
    key_hours: Hours = 0
    lookup: bool = False
    settle_minutes: Hours = 0


class JLookup(BaseModel, extra="forbid"):
    result: Literal["found", "missing"]
    at: Time


class JAction(BaseModel, extra="forbid"):
    id: str = Field(max_length=80)
    tool: str = Field(max_length=80)
    approved_call: dict | None = None
    approved_at: Time | None = None
    approval_hours: Hours = 24
    current_call: dict | None
    attempted_at: Time | None = None
    lookup: JLookup | None = None
    receipt: str | None = Field(default=None, max_length=200)
    depends_on: str | None = None


class Journal(BaseModel, extra="forbid"):
    now: Time
    tools: dict[str, JTool]
    actions: list[JAction] = Field(min_length=1, max_length=200)


@app.post("/api/check")
def check(j: Journal) -> dict:
    """The same rule on the reader's own journal. Nothing is stored."""
    done: dict[str, str] = {}
    out = []
    for a in j.actions:
        def bad(why: str, name: str = a.id):
            raise HTTPException(422, f"Action {name}: {why}")
        if a.id in done:
            bad("the id is used twice")
        if a.tool not in j.tools:
            bad(f"tool {a.tool} is not described under tools")
        if a.depends_on is not None and a.depends_on not in done:
            bad(f"depends on {a.depends_on}, which must come before it")
        if (a.approved_call is None) != (a.approved_at is None):
            bad("approved_call and approved_at go together")
        if a.lookup and not a.attempted_at:
            bad("a lookup needs an attempted_at")
        for label, t in (("approved_at", a.approved_at), ("attempted_at", a.attempted_at),
                         ("lookup", a.lookup and a.lookup.at)):
            if t and datetime.fromisoformat(t) > datetime.fromisoformat(j.now):
                bad(f"{label} is later than now")
        parent = done.get(a.depends_on, "none") if a.depends_on else "none"
        d = rules.decide(rules.Action(
            rules.Approval(a.approved_call, a.approved_at, a.approval_hours) if a.approved_at else None,
            a.current_call,
            rules.Attempt(a.attempted_at, rules.Lookup(a.lookup.result, a.lookup.at) if a.lookup else None)
            if a.attempted_at else None, a.receipt, parent),
            rules.Tool(a.tool, **j.tools[a.tool].model_dump()), j.now)
        done[a.id] = {"done": "done", "adopt": "done", "withdraw": "closed"}.get(d.verdict, "open")
        out.append({"id": a.id, "tool": a.tool, "verdict": d.verdict, "reason": d.reason,
                    "needs_person": d.verdict in rules.NEEDS_PERSON})
    return {"actions": out, "worker": sum(d["verdict"] in rules.WORKER_CAN_ACT for d in out),
            "person": sum(d["needs_person"] for d in out)}


@app.get("/api/runs/{run}/journal")
def journal(s: S, run: int) -> dict:
    """This run in the format that /api/check reads. Closed actions are left out."""
    v = engine.view(s, run)
    live = {a["id"] for a in v["actions"] if a["verdict"] != "closed"}
    actions = []
    for a in v["actions"]:
        if a["id"] not in live or (a["parent"] and a["parent"] not in live):
            continue
        call = a["sent_call"] or a["current_call"] or (a["approval"] or {}).get("call")
        if not call:
            continue
        ap = a["approval"]
        actions.append({"id": f"{a['kind']}-{a['member']}", "tool": call["tool"],
                        "approved_call": ap and ap["call"], "approved_at": ap and ap["at"],
                        "approval_hours": ap["valid_hours"] if ap else 24, "current_call": a["current_call"],
                        "attempted_at": a["attempt_at"], "lookup": a["lookup"], "receipt": a["receipt"],
                        "depends_on": f"credit-{a['member']}" if a["parent"] else None})
    return {"now": s.now, "tools": {t.name: {"dedupes_by_key": t.dedupes_by_key, "key_hours": t.key_hours,
                                             "lookup": t.lookup, "settle_minutes": t.settle_minutes}
                                    for t in TOOLS.values()}, "actions": actions}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
