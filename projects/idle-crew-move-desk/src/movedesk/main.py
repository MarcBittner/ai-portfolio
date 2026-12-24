import csv
import io
import os
import threading
from datetime import date
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import write
from .check import AT_SITE, DONE, Settings, check
from .plan import losers, make_plan, reasons
from .tables import COLUMNS, Data, TableError, Workdays, read_table, sample_tables, write_calendar

TODAY = date(2026, 3, 10)
MAX_BODY = 900_000
STANDING = {"finished", "stopped", "no-operator"}
DIFFERS = {"finished", "stopped", "no-operator", "late", "early", "past", "elsewhere", "swapped"}
slots = threading.BoundedSemaphore(2)
app = FastAPI(title="Idle crew move desk")


class SettingsIn(BaseModel):
    today: date = TODAY
    trucks: int = Field(2, ge=0, le=20)
    idle_cost: float = Field(7500, ge=0, le=1_000_000)
    late_cost: float = Field(3000, ge=0, le=1_000_000)
    mile_cost: float = Field(9, ge=0, le=1000)


class Ask(BaseModel):
    tables: dict[str, str]
    settings: SettingsIn = Field(default_factory=SettingsIn)


class Note(BaseModel):
    key: str = Field(max_length=2000)
    to: str = Field(max_length=100)
    text: str = Field(max_length=2000)


class Apply(Ask):
    move: str = Field(max_length=300)
    live: str
    channel: list[Note] = Field(default_factory=list, max_length=200)
    fault: bool = False


class Post(BaseModel):
    note: Note
    channel: list[Note] = Field(default_factory=list, max_length=200)
    fault: bool = False


class Edit(BaseModel):
    live: str
    event: str = Field(max_length=100)
    settings: SettingsIn = Field(default_factory=SettingsIn)


class Swap(BaseModel):
    machines: str
    crews: tuple[str, str]


class BodyLimit:
    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.inner(scope, receive, send)
        body, more = bytearray(), True
        while more:
            part = await receive()
            if part["type"] == "http.disconnect":
                return
            body += part.get("body", b"")
            more = part.get("more_body", False)
            if len(body) > MAX_BODY:
                answer = JSONResponse({"message": "Your tables are too large. Together they may hold about 800 KB."}, 413)
                return await answer(scope, receive, send)
        parts = iter([{"type": "http.request", "body": bytes(body), "more_body": False}])

        async def again():
            return next(parts, None) or await receive()

        await self.inner(scope, again, send)


app.add_middleware(BodyLimit)


@app.exception_handler(TableError)
def table_error(_: Request, e: TableError):
    return JSONResponse({"table": e.table, "line": e.line, "message": e.message}, 422)


@app.exception_handler(write.Conflict)
def conflict(_: Request, e: write.Conflict):
    return JSONResponse({"message": "Nothing was written. The calendar changed after you read it.", "changed": e.changed}, 409)


@app.exception_handler(RequestValidationError)
def bad_request(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    return JSONResponse({"message": f"{first['loc'][-1]}: {first['msg'][:200]}."}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {"tables": sample_tables(), "settings": SettingsIn().model_dump(mode="json"), "columns": COLUMNS}


def _work(ask: Ask):
    cfg = Settings(**ask.settings.model_dump())
    data = Data(ask.tables)
    crews, wd = check(data, cfg)
    return cfg, data, crews, wd, make_plan(data, cfg, wd, crews)


def _note(n):
    return {k: n[k] for k in ("key", "to", "text")}


def _move(m, plan, data, cfg, wd):
    leg, job = m.leg, data.jobs[m.job]
    changed = write.changes(m, plan["planner"], data, wd)
    notes = write.messages(m, plan["planner"], data, wd, changed)
    return {
        "id": m.id, "crew": m.crew, "kind": m.kind, "job": m.job, "name": job["name"], "state": job["state"], "donor": m.donor,
        "haul": wd.day(leg.haul.start) if leg.haul else None, "start": wd.day(leg.start), "end": wd.day(leg.end),
        "miles": round(leg.miles), "idleSaved": m.idle_saved, "lateSaved": m.late_saved, "extraMiles": round(m.extra_miles),
        "value": round(m.value), "today": leg.haul.start == 0 if leg.haul else leg.start == 0,
        "reasons": reasons(plan, m, data, cfg, wd),
        "others": [{"job": j, "name": data.jobs[j]["name"], "why": w} for j, w in losers(plan, m)],
        "changes": changed, "notes": [_note(n) for n in notes],
    }


@app.post("/api/check")
def run_check(ask: Ask):
    with slots:
        cfg, data, crews, wd, plan = _work(ask)
        moves = [_move(m, plan, data, cfg, wd) for m in plan["moves"]]
        standing = [c for c in crews if c.code in STANDING]
        out = {
            "today": cfg.today, "moves": moves, "value": round(sum(m["value"] for m in moves)), "complete": plan["complete"],
            "truckWorth": round(plan["truck_worth"]),
            "standing": [c.name for c in standing], "standingCost": round(len(standing) * cfg.idle_cost),
            "differs": [c.name for c in crews if c.code in DIFFERS], "unknown": [c.name for c in crews if c.code == "unknown"],
            "calls": [{"crew": c.name, "verdict": c.verdict, "ask": c.call} for c in crews if c.call],
            "briefing": write.briefing(crews, plan, data, wd, cfg, standing),
            "days": [wd.day(i) for i in range(-8, 10)],
            "crews": [_crew(c, plan, data, wd) for c in crews],
            "rules": {"done": DONE, "atSite": AT_SITE},
        }
        data.close()
    return out


def _crew(c, plan, data, wd):
    past = {wd.index(date.fromisoformat(d["date"])): d for d in c.days}
    strip = []
    for i in range(-8, 0):
        d = past.get(i)
        span = wd.index(date.fromisoformat(d["date"])) - wd.index(date.fromisoformat(d["since"])) if d and d["since"] else 1
        strip.append({"run": d and d["run_hours"], "span": span, "idle": d and d["idle_hours"], "tons": d and d["tons"]})
    booked = []
    events = ([c.current] if c.current else []) + c.upcoming
    for i in range(10):
        day = wd.day(i)
        booked.append(next((e["job"] for e in events if e["start"] <= day <= e["end"]), None))
    blocked = plan["blocked"].get(c.name, []) if c.name not in {m.crew for m in plan["moves"]} else []
    return {
        "name": c.name, "code": c.code, "verdict": c.verdict, "why": c.why, "job": c.job,
        "jobName": data.jobs[c.job]["name"] if c.job else None, "state": data.jobs[c.job]["state"] if c.job else None,
        "past": strip, "booked": booked, "free": c.free, "waits": c.waits, "swap": c.swap if c.code == "swapped" else None,
        "blocked": [{"job": j, "name": data.jobs[j]["name"], "why": w} for j, w in blocked[:3]],
    }


@app.post("/api/apply")
def apply(ask: Apply):
    with slots:
        cfg, data, _, wd, plan = _work(ask)
        move = next((m for m in plan["moves"] if m.id == ask.move), None)
        if not move:
            return JSONResponse({"message": "This move is no longer in the plan. Read the calendar again.", "changed": []}, 409)
        changed = write.changes(move, plan["planner"], data, wd)
        notes = write.messages(move, plan["planner"], data, wd, changed)
        rows = write.write(changed, ask.live, data.calendar, {move.crew})
        data.close()
    channel, sent = [n.model_dump() for n in ask.channel], []
    for i, note in enumerate(notes):
        channel, result = write.post(channel, note, ask.fault and i == 0)
        sent.append({"note": _note(note), "result": result})
    return {"calendar": write_calendar(rows), "channel": channel, "sent": sent, "written": len(changed)}


@app.post("/api/post")
def post_again(ask: Post):
    channel, result = write.post([n.model_dump() for n in ask.channel], ask.note.model_dump(), ask.fault)
    return {"channel": channel, "result": result}


@app.post("/api/edit")
def edit(ask: Edit):
    done = write.other_edit(ask.live, ask.event, Workdays(ask.settings.today))
    if not done:
        return JSONResponse({"message": "That booking is not in the calendar."}, 409)
    return {"calendar": write_calendar(done[0]), "what": done[1]}


@app.post("/api/swap")
def swap(ask: Swap):
    rows = read_table("machines", ask.machines)
    a, b = ask.crews
    if a == b or not {a, b} <= {r["crew"] for r in rows}:
        return JSONResponse({"message": "Both crews must be in the machine list."}, 409)
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(COLUMNS["machines"])
    for r in rows:
        w.writerow([{a: b, b: a}.get(r["crew"], r["crew"]), r["serial"], r["model"] or ""])
    return {"machines": out.getvalue()}


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/")
    def page():
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/{path:path}")
def elsewhere(path: str):
    if path.startswith(("api/", "assets/")) or not path:
        return JSONResponse({"message": "There is nothing at this address."}, 404)
    return RedirectResponse("/")
