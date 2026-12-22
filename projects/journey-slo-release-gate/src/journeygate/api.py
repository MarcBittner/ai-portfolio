import json
import secrets
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse

from . import exports, spec
from .state import Conflict, Day

MAX_VISITORS = 100
STATIC = Path(__file__).parent / "static"
CI_FILE = Path(__file__).parent / "gitlab-ci.yml"

app = FastAPI(title="journey-slo-release-gate")
days: OrderedDict[str, Day] = OrderedDict()


def day_for(request: Request, response: Response) -> Day:
    sid = request.cookies.get("sid", "")
    if sid not in days:
        sid = secrets.token_urlsafe(12)
        days[sid] = Day()
        response.set_cookie("sid", sid, httponly=True, samesite="lax")
        while len(days) > MAX_VISITORS:
            days.popitem(last=False)
    days.move_to_end(sid)
    return days[sid]


def view(day: Day) -> dict:
    snap = day.snapshot()
    alert = day.incident["alert"] if day.incident else None
    snap["servicenow"] = (
        exports.servicenow_event(alert, day.incident["step"]) if alert else None)
    return snap


@app.exception_handler(Conflict)
def conflict(_: Request, exc: Conflict) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/day")
def get_day(request: Request, response: Response) -> dict:
    return view(day_for(request, response))


@app.post("/api/reset")
def reset(request: Request, response: Response) -> dict:
    day = day_for(request, response)
    day.__init__()
    return view(day)


@app.post("/api/builds/{version}/gate")
def run_gate(version: str, request: Request, response: Response) -> dict:
    day = day_for(request, response)
    day.run_gate(version)
    return view(day)


@app.post("/api/builds/{version}/rehearse")
def rehearse(version: str, request: Request, response: Response) -> dict:
    day = day_for(request, response)
    day.rehearse_rollback(version)
    return view(day)


@app.post("/api/builds/{version}/promote")
def promote(version: str, request: Request, response: Response) -> dict:
    day = day_for(request, response)
    day.promote(version)
    return view(day)


@app.post("/api/rollback")
def rollback(request: Request, response: Response) -> dict:
    day = day_for(request, response)
    day.rollback()
    return view(day)


@app.post("/api/review")
def review(request: Request, response: Response) -> dict:
    day = day_for(request, response)
    day.write_review()
    return view(day)


@app.get("/api/slo.yaml")
def slo_yaml() -> PlainTextResponse:
    return PlainTextResponse(spec.SPEC_PATH.read_text())


@app.get("/api/dynatrace.json")
def dynatrace() -> Response:
    return PlainTextResponse(json.dumps(exports.dynatrace_slos(), indent=2),
                             media_type="application/json")


@app.get("/api/gitlab-ci.yml")
def gitlab() -> PlainTextResponse:
    return PlainTextResponse(CI_FILE.read_text())
