import hashlib
import json
import threading
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import sample, store, week
from .dataset import DataError, build, read_csv, write_csv
from .evidence import Assumptions, evaluate, shown
from .rules import ACTION_WORDS, SIGNALS, Rule, with_rule, without_rule
from .suggest import find

HEAD = "Head of fraud and security"
APPROVERS = [HEAD, "Payments lead"]
MAX_BODY = 4_000_000
WEB = Path(__file__).resolve().parents[2] / "web" / "dist"
heavy = threading.BoundedSemaphore(2)  # each uploaded file is parsed in memory
WAIT = 20


@contextmanager
def one_of_few():
    if not heavy.acquire(timeout=WAIT):
        raise HTTPException(429, "Other visitors' files are being judged. Try again in a moment.")
    try:
        yield
    finally:
        heavy.release()


@asynccontextmanager
async def lifespan(_):
    sample.history(30)
    yield


app = FastAPI(title="Cash-out control release gate", lifespan=lifespan)


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["set", "remove"]
    rule: Rule | None = None
    rule_id: str | None = Field(None, max_length=3)

    @model_validator(mode="after")
    def complete(self):
        if (self.rule is None) == (self.kind == "set") or (self.rule_id is None) == (self.kind == "remove"):
            raise ValueError("send a rule to set, or the rule_id to remove")
        return self


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    change: Change
    assumptions: Assumptions = Assumptions()
    csv: str | None = None


class Queue(BaseModel):
    assumptions: Assumptions = Assumptions()


class Release(BaseModel):
    model_config = ConfigDict(extra="forbid")
    change: Change
    assumptions: Assumptions = Assumptions()
    stamp: str
    approver: str


class WeekRun(BaseModel):
    scenario: Literal["fault", "attack", "quiet"]


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() and "transfer-encoding" in request.headers:
            return JSONResponse({"detail": "Send the request with a content length"}, 411)
        if size.isdigit() and int(size) > MAX_BODY:
            return JSONResponse({"detail": "The file is larger than 4 MB. Send a shorter period."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def readable(_, error: RequestValidationError):
    return JSONResponse({"detail": explain(error.errors()[0])}, 422)


def explain(error: dict) -> str:
    """Name the field as the page does."""
    where = [str(x) for x in error["loc"] if x != "body"]
    if where[:1] == ["assumptions"] and where[-1] in Assumptions.model_fields:
        field = Assumptions.model_fields[where[-1]]
        low, high = (next(getattr(m, k) for m in field.metadata if hasattr(m, k)) for k in ("ge", "le"))
        number = "a whole number" if field.annotation is int else "a number"
        return f"{field.title}: enter {number} from {shown(where[-1], low)} to {shown(where[-1], high)}"
    if where[-1:] == ["name"]:
        return "The rule needs a name of 1 to 60 characters"
    if error["type"] == "value_error":
        return error["msg"].removeprefix("Value error, ")
    if "conditions" in where and "value" in where:
        return "Fill in a value for each condition"
    return f"{' '.join(where)}: {error['msg']}".strip(": ")


@app.exception_handler(DataError)
async def bad_file(_, error: DataError):
    return JSONResponse({"detail": str(error)}, 422)


def plain(x):
    if isinstance(x, dict):
        return {k: plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    return x.item() if isinstance(x, np.generic) else x


def apply(live: list[Rule], change: Change) -> tuple[list[Rule], Rule]:
    if change.kind == "set":
        return with_rule(live, change.rule), change.rule
    old = next((r for r in live if r.id == change.rule_id), None)
    if old is None:
        raise HTTPException(422, f"{change.rule_id} is not a live rule")
    return without_rule(live, old.id), old


def author_of(change: Change) -> str:
    """A queued proposal belongs to whoever sent it. Any edit makes it the desk's own."""
    return next((p["author"] for p in sample.PROPOSALS if change.kind == "set" and p["rule"] == change.rule), HEAD)


def stamp(n: int, change: Change, a: Assumptions, result: dict) -> str:
    body = json.dumps([n, change.model_dump(), a.model_dump(), plain(result["change"]), result["verdict"]], sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()[:16]


def view(state: dict) -> dict:
    n, policy = store.live(state)
    first = {r.id: r for r in sample.FIRST_POLICY}
    changed = {r.id for r in policy if first.get(r.id) != r}
    return {
        "live": n, "policy": [{**r.model_dump(), "text": r.text()} for r in policy], "week": state["week"],
        "versions": [{**{k: v for k, v in x.items() if k != "policy"},
                      "rules": [Rule(**r).text() for r in x["policy"]]} for x in state["versions"]],
        "proposals": [{**p, "rule": p["rule"].model_dump(), "text": p["rule"].text(),
                       "in_live": p["rule"].id in changed} for p in sample.PROPOSALS],
        "signals": {k: {"label": v[0], "kind": v[1]} for k, v in SIGNALS.items()},
        "actions": ACTION_WORDS, "approvers": APPROVERS, "scenarios": sample.SCENARIOS,
        "defaults": Assumptions().model_dump(),
        "labels": {k: f.title for k, f in Assumptions.model_fields.items()}, "partners": sample.PARTNERS}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def get_state():
    return view(store.load())


@app.get("/api/sample.csv", response_class=PlainTextResponse)
def sample_csv():
    return PlainTextResponse(write_csv(sample.history_rows()), media_type="text/csv",
                             headers={"content-disposition": 'attachment; filename="cash-outs.csv"',
                                      "cache-control": "private, no-store"})


@app.post("/api/queue")
def queue(q: Queue):
    n, live = store.live(store.load())
    frame, out = sample.history(q.assumptions.window_days), []
    for p in sample.PROPOSALS:
        r = evaluate(frame, live, with_rule(live, p["rule"]), q.assumptions, p["rule"])
        out.append({"id": p["id"], "verdict": r["verdict"], "reason": r["reason"],
                    "claimed": r["bridge"][0]["amount"], "net_saving": r["change"]["net_saving"]})
    return plain({"live": n, "today": r["live"], "verdicts": out})


@app.post("/api/evaluate")
def post_evaluate(q: Question):
    n, live = store.live(store.load())
    proposed, focus = apply(live, q.change)
    if q.csv is None:
        result = evaluate(sample.history(q.assumptions.window_days), live, proposed, q.assumptions, focus)
        mark = stamp(n, q.change, q.assumptions, result)
    else:
        with one_of_few():
            frame = build(read_csv(q.csv), q.assumptions.window_days)
            result, mark = evaluate(frame, live, proposed, q.assumptions, focus), None
    text = focus.text() if q.change.kind == "set" else f"Turn off {focus.name}"
    return plain({**result, "stamp": mark, "author": author_of(q.change), "live_version": n, "text": text})


@app.post("/api/suggest")
def post_suggest(q: Question, request: Request):
    _, live = store.live(store.load())
    _, focus = apply(live, q.change)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    if q.csv is None:
        return plain(find(sample.history(q.assumptions.window_days), live, focus, q.assumptions, visitor))
    with one_of_few():
        frame = build(read_csv(q.csv), q.assumptions.window_days)
        return plain(find(frame, live, focus, q.assumptions, visitor))


@app.post("/api/ship")
def ship(q: Release):
    if q.approver not in APPROVERS:
        raise HTTPException(422, f"Only {' or '.join(APPROVERS)} can approve a change to the payout rules")
    with store.lock:
        state = store.load()
        n, live = store.live(state)
        proposed, focus = apply(live, q.change)
        result = evaluate(sample.history(q.assumptions.window_days), live, proposed, q.assumptions, focus)
        if stamp(n, q.change, q.assumptions, result) != q.stamp:
            raise HTTPException(409, f"The rule, the costs or the live rules (now v{n}) changed after this result was "
                                     "shown. Read the new result, then approve that.")
        if result["verdict"] != "ship":
            raise HTTPException(422, f"Not released. {result['reason']}")
        author = author_of(q.change)
        if author == q.approver:
            raise HTTPException(409, f"{author} wrote this version, so someone else has to approve it")
        text = focus.text() if q.change.kind == "set" else f"Turn off {focus.name}"
        moved = q.assumptions.moved()
        reason = result["reason"] + (f" Changed before release: {moved}." if moved else "")
        store.add_version(state, proposed, text, author, q.approver, reason)
        state["week"] = None
        return plain(view(store.save(state)))


@app.post("/api/week/run")
def run_week(q: WeekRun):
    with store.lock:
        state = store.load()
        if state["week"] and state["week"]["alarm"] and state["week"]["alarm"]["kind"] == "fault":
            raise HTTPException(409, "A rule was taken out in this week. Release the fix, or reset the sample data.")
        n, live = store.live(state)
        result = week.run(live, q.scenario)
        alarm = result["alarm"]
        if alarm and alarm["kind"] == "fault":
            store.add_version(state, without_rule(live, alarm["rule_id"]), f"Take out {alarm['rule_name']}", "Tripwire",
                              "Automatic", f"{alarm['hits']} hits in 24 hours, limit {alarm['limit']}. "
                                           f"{alarm['signal']['label']} left its normal range.")
        state["week"] = plain({**result, "version": n, "released": None})
        return plain(view(store.save(state)))


@app.post("/api/week/release")
def release_held():
    with store.lock:
        state = store.load()
        ran = state["week"]
        if not ran or not ran["alarm"] or ran["alarm"]["kind"] != "fault":
            raise HTTPException(409, "There are no wrongly held cash-outs to release")
        if ran["released"]:
            raise HTTPException(409, "These cash-outs were already released. Nobody is paid twice.")
        ran["released"] = {"count": ran["alarm"]["release_count"], "amount": ran["alarm"]["release_amount"],
                           "kept": len(ran["alarm"]["held"]) - ran["alarm"]["release_count"]}
        return plain(view(store.save(state)))


@app.post("/api/reset")
def reset():
    return view(store.reset())


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
