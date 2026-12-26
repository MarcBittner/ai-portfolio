import os
from datetime import date
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from . import ai
from .counting import count, show
from .plan import apply_plan, make_plan
from .reader import TooMuch, key_for
from .sample import DOCKET, MATTER, ORDERS, TODAY, WRONG_READING
from .store import Conflict, Gone, Store

MAX_TEXT = 12_000
MAX_ENTRIES = 60
MAX_BODY = 400_000

app = FastAPI(title="Court order docket update", docs_url="/docs", redoc_url=None)
store = Store()

Id = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=80)]
Ref = Annotated[str, StringConstraints(max_length=90)]
EARLIEST, LATEST = date(1990, 1, 1), date(2100, 12, 31)
Day = Annotated[date, Field(ge=EARLIEST, le=LATEST)]
Text = Annotated[str, StringConstraints(max_length=MAX_TEXT)]
Days = Annotated[int, Field(ge=1, le=730)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Entry(Strict):
    id: Annotated[str, StringConstraints(min_length=1, max_length=90)]
    name: Annotated[str, StringConstraints(min_length=1, max_length=80)]
    key: Annotated[str, StringConstraints(min_length=1, max_length=90)]
    kind: Literal["order", "rule", "service", "agreed"]
    date: Day | None = None
    source: Annotated[str, StringConstraints(max_length=160)] = ""
    anchor: Ref = ""
    days: Days | None = None
    direction: Literal["", "before", "after"] = ""
    mail: bool = False
    trigger: Day | None = None
    done: bool = False
    off: bool = False


class History(Strict):
    title: Annotated[str, StringConstraints(max_length=200)]
    lines: Annotated[list[Annotated[str, StringConstraints(max_length=400)]], Field(max_length=80)]


class Copy(BaseModel):
    """The browser's copy of its own workspace, handed back after a restart."""
    id: Id
    version: Annotated[int, Field(ge=1, le=10**6)]
    today: Day
    entries: Annotated[list[Entry], Field(max_length=MAX_ENTRIES)]
    history: Annotated[list[History], Field(max_length=30)] = []
    undo: Annotated[list[Entry], Field(max_length=MAX_ENTRIES)] | None = None


class Start(Strict):
    copy_: Annotated[Copy | None, Field(alias="copy")] = None


class Versioned(Strict):
    version: int


class NewEntry(Versioned):
    name: Name
    kind: Literal["order", "rule", "service", "agreed"]
    source: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    date: Day | None = None
    anchor: Ref = ""
    days: Days | None = None
    direction: Literal["", "before", "after"] = ""
    mail: bool = False
    trigger: Day | None = None


class DoneIn(Versioned):
    done: bool


class TodayIn(Versioned):
    today: Day


class PlanIn(Strict):
    text: Text
    reader: Literal["auto", "rules", "wrong"] = "auto"
    model_ops: Annotated[list[Any], Field(max_length=60)] | None = None
    decisions: Annotated[dict[Annotated[str, StringConstraints(max_length=160)], Ref], Field(max_length=120)] = {}


class ApproveIn(PlanIn, Versioned):
    fingerprint: Annotated[str, StringConstraints(max_length=40)]


@app.middleware("http")
async def limits(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"detail": "This is too long. Paste only the order."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.exception_handler(Gone)
async def gone(_, __):
    return JSONResponse({"detail": "This calendar is no longer on the server."}, 410)


@app.exception_handler(Conflict)
async def conflict(_, __):
    return JSONResponse({"detail": "The calendar changed since this page read it."}, 409)


@app.exception_handler(TooMuch)
async def too_much(_, exc):
    return JSONResponse({"detail": str(exc)}, 422)


def _dump(e: Entry) -> dict:
    return e.model_dump(mode="json")


def _check_copy(entries: list[Entry]):
    """A copy may not hold a deadline that counts from nothing or from itself."""
    by_id = {e.id: e for e in entries}
    if len(by_id) != len(entries):
        raise HTTPException(422, "The copy holds the same deadline twice.")
    for e in entries:
        if e.kind == "service" and not (e.trigger and e.days and e.direction):
            raise HTTPException(422, "The copy holds a deadline without its day of service.")
        seen, at = set(), e
        while at.kind == "rule":
            if at.id in seen or at.anchor not in by_id or not at.days or not at.direction:
                raise HTTPException(422, "The copy holds a deadline that cannot be counted.")
            seen.add(at.id)
            at = by_id[at.anchor]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    return {"matter": MATTER, "orders": ORDERS, "model": ai.available()}


@app.post("/api/workspaces")
def create(body: Start):
    c = body.copy_
    if not c:
        return store.create(TODAY.isoformat(), DOCKET)
    _check_copy(c.entries)
    if c.undo:
        _check_copy(c.undo)
    return store.create(c.today.isoformat(), [_dump(e) for e in c.entries], wid=c.id, version=c.version,
                        history=[h.model_dump() for h in c.history], undo=[_dump(e) for e in c.undo] if c.undo else None)


@app.get("/api/workspaces/{wid}")
def read(wid: Id):
    return store.get(wid)


@app.post("/api/workspaces/{wid}/reset")
def reset(wid: Id, body: Versioned):
    return store.change(wid, body.version, lambda _: {
        "today": TODAY.isoformat(), "entries": DOCKET, "title": "Sample data reset", "lines": []})


@app.post("/api/workspaces/{wid}/today")
def set_today(wid: Id, body: TodayIn):
    return store.change(wid, body.version, lambda _: {"today": body.today.isoformat()})


@app.post("/api/workspaces/{wid}/deadlines")
def add(wid: Id, body: NewEntry):
    def edit(state):
        entries = state["entries"]
        if len(entries) >= MAX_ENTRIES:
            raise HTTPException(422, f"This calendar holds at most {MAX_ENTRIES} deadlines.")
        if any(e["name"].lower() == body.name.lower() for e in entries):
            raise HTTPException(422, "A deadline with this name is already on the calendar.")
        n = 1
        while any(e["id"] == f"own-{n}" for e in entries):
            n += 1
        new = Entry(id=f"own-{n}", name=body.name, key=key_for(body.name) or f"own-{n}", kind=body.kind, source=body.source)
        if body.kind == "rule":
            anchor = next((e for e in entries if e["id"] == body.anchor), None)
            if not anchor or not body.days or not body.direction:
                raise HTTPException(422, "Say how many days, before or after, and which deadline it counts from.")
            new.anchor, new.days, new.direction = anchor["id"], body.days, body.direction
            new.date = count(date.fromisoformat(anchor["date"]), body.days, body.direction).date if anchor["date"] else None
            new.off = new.date is None
            new.source = new.source or "Counted by rule"
        elif body.kind == "service":
            if not body.trigger or not body.days:
                raise HTTPException(422, "Give the day of service and the number of days.")
            new.trigger, new.days, new.direction, new.mail = body.trigger, body.days, "after", body.mail
            new.date = count(body.trigger, body.days, mail=body.mail).date
            new.source = new.source or "Counted from service"
        else:
            if not body.date:
                raise HTTPException(422, "Give the date.")
            new.date = body.date
            new.source = new.source or ("Set by the court" if body.kind == "order" else "Agreed by counsel")
        e = _dump(new)
        return {"entries": [*entries, e], "title": f"Added: {body.name}", "lines": [f"Due {show(new.date)}" if new.date else "No date yet"]}
    return store.change(wid, body.version, edit)


@app.post("/api/workspaces/{wid}/deadlines/{eid}/done")
def set_done(wid: Id, eid: Ref, body: DoneIn):
    def edit(state):
        e = _entry(state, eid)
        return {"entries": [x | {"done": body.done} if x is e else x for x in state["entries"]],
                "title": f"{'Done' if body.done else 'Opened again'}: {e['name']}", "lines": []}
    return store.change(wid, body.version, edit)


@app.post("/api/workspaces/{wid}/deadlines/{eid}/remove")
def remove(wid: Id, eid: Ref, body: Versioned):
    def edit(state):
        e = _entry(state, eid)
        users = [x["name"] for x in state["entries"] if x["kind"] == "rule" and x["anchor"] == eid]
        if users:
            raise HTTPException(409, f"Other deadlines count from this one: {', '.join(users)}. Remove them first.")
        return {"entries": [x for x in state["entries"] if x is not e], "title": f"Removed: {e['name']}", "lines": []}
    return store.change(wid, body.version, edit)


def _entry(state, eid):
    e = next((x for x in state["entries"] if x["id"] == eid), None)
    if not e:
        raise HTTPException(404, "This deadline is not on the calendar.")
    return e


@app.post("/api/workspaces/{wid}/plan")
def plan(wid: Id, body: PlanIn):
    state = store.get(wid)
    if not body.text.strip():
        raise HTTPException(422, "Paste an order first.")
    ops, label = body.model_ops, None
    if ops is None and body.reader == "wrong":
        if body.text != ORDERS[0]["text"]:
            raise HTTPException(422, "The planted wrong reading belongs to the first sample order.")
        ops, label = WRONG_READING, "Planted wrong reading"
    elif ops is None and body.reader == "auto":
        ops, label = ai.ask(body.text, state["entries"], wid[:12])
    p = make_plan(state["entries"], body.text, date.fromisoformat(state["today"]), model_ops=ops, decisions=body.decisions)
    return p | {"version": state["version"], "model_ops": ops, "label": label}


@app.post("/api/workspaces/{wid}/approve")
def approve(wid: Id, body: ApproveIn):
    def edit(state):
        p = make_plan(state["entries"], body.text, date.fromisoformat(state["today"]), model_ops=body.model_ops, decisions=body.decisions)
        if p["fingerprint"] != body.fingerprint:
            raise Conflict
        if any(not h["answer"] for h in p["holds"]):
            raise HTTPException(409, "Answer the open questions first.")
        if not p["ready"]:
            raise HTTPException(409, "This order changes nothing on the calendar.")
        entries = apply_plan(state["entries"], p, f"Order of {show(date.fromisoformat(p['order_date']))}" if p["order_date"] else "Pasted order")
        if len(entries) > MAX_ENTRIES:
            raise HTTPException(422, f"This calendar holds at most {MAX_ENTRIES} deadlines.")

        def say(d):
            return show(date.fromisoformat(d)) if d else "no date"
        lines = [f"{r['name']}: {say(r['before'])} → {say(r['after'])}" for r in p["rows"] if r["status"] in ("moves", "off", "new")]
        n = len(lines)
        return {"entries": entries, "title": f"Order approved, {n} change{'' if n == 1 else 's'}", "lines": lines, "undoable": True}
    return store.change(wid, body.version, edit)


@app.post("/api/workspaces/{wid}/undo")
def undo(wid: Id, body: Versioned):
    def edit(state):
        if not state["undo"]:
            raise HTTPException(409, "There is no approval to undo.")
        return {"entries": state["undo"], "title": "Approval undone", "lines": []}
    return store.change(wid, body.version, edit)


@app.api_route("/api/{rest:path}", methods=["GET", "POST"], include_in_schema=False)
def unknown(rest: str):
    raise HTTPException(404, "No such address.")


DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def page():
        return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
