"""HTTP API. The server keeps no visitor data: the browser sends the whole bench with each call."""
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field, model_validator

from . import ai, engine, release, sample
from .models import Bench, Case, Definition, Expected, Line, Request, Step, Strict

MAX_BODY = 500_000
app = FastAPI(title="Agent prompt release bench")


class OneCase(Strict):
    definition: Definition
    case: Case
    step: Step
    runner: Literal["rules", "model"] = "rules"


class OneRequest(Strict):
    definition: Definition
    request: Request


class RightAnswer(Strict):
    request: Request
    expected: Expected


class Release(Bench):
    kind: Literal["release", "rollback"] = "release"
    number: int = Field(ge=1, le=9999)
    replaces: int = Field(ge=1, le=9999)
    restores: int | None = Field(default=None, ge=1, le=9999)
    reason: Line

    @model_validator(mode="after")
    def rollback_names_its_version(self):
        if (self.kind == "rollback") != (self.restores is not None):
            raise ValueError("a rollback, and only a rollback, names the version it restores")
        return self


class LimitBody:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] == "POST":
            size = dict(scope["headers"]).get(b"content-length", b"")
            if not size.isdigit() or int(size) > MAX_BODY:
                status, text = (413, "That is too much text for one call.") if size.isdigit() else (411, "Send a length.")
                return await JSONResponse({"error": text}, status)(scope, receive, send)
        return await self.app(scope, receive, send)


app.add_middleware(LimitBody)


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["x-content-type-options"] = "nosniff"
    response.headers["referrer-policy"] = "no-referrer"
    if request.url.path in ("/", "/index.html"):
        response.headers["cache-control"] = "no-cache"
        response.headers["content-security-policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"
    return response


@app.exception_handler(RequestValidationError)
async def unreadable(_, exc):
    first = exc.errors()[0]
    where = ".".join(str(p) for p in first["loc"] if p != "body")
    return JSONResponse({"error": f"{where or 'input'}: {first['msg'].removeprefix('Value error, ')}"}, 422)


@app.get("/health")
def health():
    return {"status": "ok", "model": "connected" if ai.configured() else "none"}


@app.get("/api/sample")
def get_sample():
    return {
        "versions": [{"number": 3, "definition": sample.V3, "log": None, "design": None}],
        "draft": sample.V4, "reason": sample.REASON, "cases": sample.CASES, "handbook": sample.HANDBOOK,
        "labels": engine.LABELS, "routes": engine.ROUTES,
        "values": {p: [{"value": v, "label": t} for v, t in values.items()] for p, values in engine.VALUES.items()},
        "model": ai.configured(),
    }


async def _compared(bench: Bench) -> tuple[dict, str]:
    old = new = None
    lost: list[dict] = []
    evidence = f"rule runner on all {len(bench.cases)} tests, no model"
    if bench.runner == "model":
        jobs = [(d.read, c) for d in (bench.published, bench.draft) for c in bench.cases]
        got = await ai.read_all(jobs)
        ids, count = [c.id for c in bench.cases], len(bench.cases)
        old, new = dict(zip(ids, got[:count], strict=True)), dict(zip(ids, got[count:], strict=True))
        lost = [g for g in got if "fallback" in g]
        names = sorted({g["model"] for g in got if "model" in g})
        evidence = (f"{', '.join(names) or 'the model'} read {len(got) - len(lost)} of {len(got)} requests for the two "
                    "versions, one answer each, replies from the template")
    answered = "rules" if not new or len(lost) == 2 * len(bench.cases) else "mixed" if lost else "model"
    report = await run_in_threadpool(engine.compare, bench.published, bench.draft, bench.cases, old, new)
    if bench.runner == "model":
        text = (f"The rule runner stood in for {len(lost)} readings: {lost[0]['fallback']}" if lost
                else "The model answered every reading")
        report["gates"].append({"id": "model", "ok": not lost, "text": text})
        report["may_publish"] = report["may_publish"] and not lost
    return report | {"runner": bench.runner, "answered_by": answered, "evidence": evidence,
                     "prompt_before": ai.read_prompt(bench.published.read), "prompt": ai.read_prompt(bench.draft.read),
                     "reply_prompt": ai.reply_prompt(bench.draft.reply)}, evidence


@app.post("/api/compare")
async def compare(bench: Bench):
    return (await _compared(bench))[0]


@app.post("/api/replay")
async def replay(body: OneCase):
    reading = await ai.read(body.definition.read, body.case.request) if body.runner == "model" else None
    return engine.replay(body.definition, body.case, body.step, reading)


@app.post("/api/single-changes")
def single_changes(bench: Bench):
    return engine.single_changes(bench.published, bench.draft, bench.cases)


@app.post("/api/run")
async def run(body: OneRequest):
    reading = await ai.read(body.definition.read, body.request)
    out = engine.run_steps(body.definition, body.request, reading)
    if reading.get("silent"):
        out["reply"] |= {"fallback": reading["fallback"]}
    else:
        out["reply"] = await ai.reply(body.definition.reply, body.request, out["read"], out["lookup"],
                                      out["decide"])
    return {"request": body.request, "steps": out}


@app.post("/api/right-answer")
def right_answer(body: RightAnswer):
    """What the handbook says for facts the visitor confirmed, so a wrong test is noticed before it is saved."""
    return engine.by_the_handbook(body.request, body.expected)


@app.post("/api/release")
async def publish(body: Release):
    report, evidence = await _compared(body)
    if body.kind == "release" and not report["may_publish"]:
        blocked = "; ".join(g["text"] for g in report["gates"] if not g["ok"])
        return JSONResponse({"error": f"Not published. {blocked}.", "report": report}, 409)
    today = datetime.now(UTC).date()
    return {
        "report": report,
        "version": {
            "number": body.number, "definition": body.draft,
            "log": release.change_log(report, body.published, body.draft, body.cases, body.number, body.replaces,
                                      body.reason, evidence, today, body.restores),
            "design": release.design_document(body.draft, report, body.cases, body.number, evidence, today),
        },
    }


WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
