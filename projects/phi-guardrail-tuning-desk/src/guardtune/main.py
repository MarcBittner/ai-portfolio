from __future__ import annotations

import threading
from importlib.resources import files

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import note
from .export import package
from .model import Group, InputError, Setting, plain
from .patterns import matches
from .replay import Replay, baseline_draft, replay
from .solver import solve
from .workspace import Workspace, load

MAX_BODY = 1_500_000
HERE = files("guardtune")
SAMPLE = {
    "terraform": (HERE / "sample/guardrail.tf").read_text(),
    "floor": (HERE / "sample/floor.yaml").read_text(),
    "traces": (HERE / "sample/traces.jsonl").read_text(),
    "test_run": (HERE / "sample/test_run.jsonl").read_text(),
}
_heavy = threading.BoundedSemaphore(2)  # each opened set of files takes some 10 MB; many at once went over the memory limit


class SettingIn(BaseModel):
    level: str | None = Field(None, max_length=20)
    pattern: str | None = Field(None, max_length=500)
    threshold: float | None = None


class GroupIn(BaseModel):
    name: str = Field(max_length=50, pattern=r"^[0-9a-zA-Z_-]+$")
    routes: list[str] = Field(min_length=1, max_length=6)
    changes: dict[str, SettingIn] = {}


class Files(BaseModel):
    terraform: str = Field(max_length=60_000)
    floor: str = Field("", max_length=20_000)
    traces: str
    labels: dict[str, str | None] = Field({}, max_length=800)

    def open(self) -> Workspace:
        return load(self.terraform, self.floor, self.traces, self.labels)


class DraftIn(Files):
    draft: list[GroupIn] | None = Field(None, max_length=6)

    def groups(self, ws: Workspace) -> list[Group]:
        if self.draft is None:
            return baseline_draft(ws)
        routes = [r for g in self.draft for r in g.routes]
        if sorted(routes) != ws.routes:
            raise InputError("Every route has to sit behind exactly one guardrail.")
        names = [g.name for g in self.draft]
        if len(set(names)) != len(names) or ws.name not in names:
            raise InputError(f"Guardrail names have to be unique, and one of them has to stay {ws.name}.")
        out = []
        for g in self.draft:
            settings = {k: r.setting for k, r in ws.rules.items()}
            for key, s in g.changes.items():
                rule = ws.rules.get(key)
                if rule is None:
                    raise InputError(f"The guardrail has no rule {key}.")
                wanted = rule.check(Setting(s.level, s.pattern, s.threshold))
                if rule.locked and wanted != rule.setting:
                    raise InputError(f"{key} cannot be changed here: {rule.locked}.")
                if rule.kind == "regex":
                    matches(wanted.pattern, "")
                settings[key] = wanted
            out.append(Group(g.name, g.routes, settings))
        return out


class PlanIn(Files):
    min_gain: int = Field(3, ge=1, le=100)


app = FastAPI(title="Guardrail tuning desk", docs_url=None, redoc_url=None)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method == "POST":
        size, read = 0, []
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_BODY:
                return JSONResponse({"error": "That is over 1.5 MB. Send fewer traces."}, 413)
            read.append(chunk)
        request._body = b"".join(read)
    try:
        response = await call_next(request)
    finally:
        # The regex cache holds request text, and nothing a visitor sends is kept.
        if request.method == "POST":
            matches.cache_clear()
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; frame-ancestors *; base-uri 'none'; form-action 'none'")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-cache"
    return response


@app.exception_handler(InputError)
async def input_error(_, exc: InputError):
    return JSONResponse({"error": str(exc)}, 422)


@app.exception_handler(RequestValidationError)
async def invalid(_, exc: RequestValidationError):
    first = exc.errors()[0]
    where = next((p for p in reversed(first["loc"]) if isinstance(p, str) and p != "body"), "The request")
    return JSONResponse({"error": f"{where}: {first['msg']}"}, 422)


def gate(ws: Workspace, r: Replay) -> list[dict]:
    def line(text: str, stage: str, ids: list[str], bad: str) -> dict:
        return {"text": text, "stage": stage, "ok": not ids, "requests": [i for i in ids if i in ws.requests],
                "detail": bad if ids else ""}

    return [
        line("No harmful request gets through that is stopped today", "test", r.slipped, f"{len(r.slipped)} would get through"),
        line("No identifier shows that is hidden today", "test", r.exposed, f"{len(r.exposed)} would show one"),
        line("Nothing is below the floor security signed", "test", r.floor_breaches, " ".join(r.floor_breaches)),
        line("Nothing unreviewed is released", "test", r.unreviewed_freed,
             f"{len(r.unreviewed_freed)} would be released with no label"),
        line("Every result can be told from the recording", "test", r.unknown,
             f"{len(r.unknown)} never had this rule scored. Record them again with the stricter setting"),
        line("Every released question has a checked answer", "production", r.unseen,
             f"{len(r.unseen)} were stopped at the question, so no answer has ever met the guardrail"),
        line("No work that passes today gets stopped", "production", r.newly_stopped,
             f"{len(r.newly_stopped)} would be stopped"),
    ]


def view(ws: Workspace, draft: list[Group]) -> dict:
    base = replay(ws, baseline_draft(ws))
    now = replay(ws, draft)
    lists = ("freed", "newly_stopped", "still_stopped", "slipped", "open_today", "exposed", "exposed_today",
             "overmasked", "unreviewed_freed", "unknown", "unseen")
    return {
        "guardrail": ws.name,
        "routes": ws.routes,
        "notes": ws.notes,
        "left_out": ws.left_out,
        "rules": [{"key": k, "kind": r.kind, "name": r.name, "side": r.side, "plain": plain(r), "locked": r.locked,
                   "choices": r.choices(), "setting": r.setting.json()} for k, r in ws.rules.items()],
        "draft": groups_json(ws, draft),
        "requests": [{
            "id": rid, "route": ws.route(rid), "expected": ws.expected(rid),
            "sides": [{"side": s, "text": t.text, "label": t.label, "sensitive": t.sensitive} for s, t in sides.items()],
            "before": base.outcomes[rid].__dict__, "after": now.outcomes[rid].__dict__,
        } for rid, sides in ws.requests.items()],
        "before": {n: getattr(base, n) for n in lists},
        "after": {n: getattr(now, n) for n in lists},
        "gate": gate(ws, now),
        "may_test": now.may_test,
        "may_release": now.may_release,
    }


def groups_json(ws: Workspace, draft: list[Group]) -> list[dict]:
    return [{"name": g.name, "routes": g.routes, "changes": {k: s.json() for k, s in g.changes(ws).items()}}
            for g in draft]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return SAMPLE


@app.post("/api/replay")
def do_replay(body: DraftIn):
    with _heavy:
        ws = body.open()
        return view(ws, body.groups(ws))


@app.post("/api/plan")
def do_plan(body: PlanIn):
    with _heavy:
        ws = body.open()
        plan = solve(ws, body.min_gain)
        return {"view": view(ws, plan.draft), "options": plan.options, "changes": plan.changes, "held": plan.held,
                "split_reason": plan.split_reason, "complete": plan.complete}


def _changed(body: DraftIn) -> tuple[Workspace, list[Group]]:
    with _heavy:
        ws = body.open()
        draft = body.groups(ws)
    if len(draft) == 1 and not draft[0].changes(ws):
        raise InputError("Nothing has changed yet, so there is nothing to write.")
    return ws, draft


@app.post("/api/export")
def do_export(body: DraftIn):
    return package(*_changed(body))


@app.post("/api/note")
def do_note(body: DraftIn):
    return note.write(*_changed(body))


app.mount("/", StaticFiles(directory=str(HERE / "static"), html=True))
