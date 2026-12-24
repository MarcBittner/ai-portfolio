import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import note, sample
from .loader import DataError, load
from .plan import ACTIONS, make_plan
from .rules import LINKS, check_idea, diagnose

app = FastAPI(title="AI adoption stall finder")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 4_000_000


class Files(BaseModel):
    people: str
    groups: str
    usage: str
    workflows: str


class Settings(BaseModel):
    goal: int = Field(50, ge=5, le=100)
    hours: int = Field(60, ge=0, le=500)
    days: int = Field(8, ge=0, le=60)
    weeks: int = Field(12, ge=1, le=26)
    licence: float = Field(30, ge=0, le=10_000, allow_inf_nan=False)
    hour_value: float = Field(60, ge=0, le=10_000, allow_inf_nan=False)


class Review(BaseModel):
    """Everything a review needs travels with the request, so the server keeps nothing between two of them."""
    files: Files | None = None
    assume: dict[str, list[str]] = {}
    must: list[str] = []
    settings: Settings = Settings()


class Idea(Review):
    group: str
    action: str


class Note(Review):
    group: str


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Send the size of the request"}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": f"The files are larger than {MAX_BODY // 1_000_000} MB together"}, 413)
    return await call_next(request)


@app.exception_handler(DataError)
def bad_data(_: Request, e: DataError) -> JSONResponse:
    return JSONResponse({"detail": "The files cannot be used yet", "problems": e.problems}, 422)


def study(body: Review) -> tuple[dict, dict]:
    data = load(body.files.model_dump() if body.files else sample.files())
    result = diagnose(data, body.assume, body.settings.goal)
    if not result["groups"]:
        raise DataError(["people: every group has fewer than five people, so none can be shown"])
    about = {"weeks": data.weeks, "latest": data.latest.isoformat(), "warnings": data.warnings,
             "sample": body.files is None}
    return result, about


def pick(groups: list[dict], gid: str) -> dict:
    found = next((g for g in groups if g["id"] == gid), None)
    if not found:
        raise HTTPException(404, "No such group in these files")
    return found


def money(result: dict, s: Settings) -> dict:
    month = 52 / 12
    groups = result["groups"]
    licences, steady = sum(g["licensed"] for g in groups), sum(g["habit"] for g in groups)
    timed = result["hours"]["timed"]
    cost = licences * s.licence
    return {
        "timed_week": round(timed, 1), "claimed_week": round(result["hours"]["claimed"], 1),
        "value_month": round(timed * month * s.hour_value), "licence_month": round(cost),
        "licences": licences, "steady": steady, "idle": sum(g["idle"] for g in groups),
        "idle_month": round(sum(g["idle"] for g in groups) * s.licence),
        "per_steady": round(cost / steady) if steady else None,
        "break_even_week": round(cost / month / s.hour_value, 1) if s.hour_value else None,
        "groups": [{"id": g["id"], "name": g["name"], "steady": g["habit"], "licensed": g["licensed"],
                    "idle": g["idle"], "timed_week": round(g["hours"], 1), "claimed_week": round(g["claimed"], 1),
                    "net_month": round(g["hours"] * month * s.hour_value - g["licensed"] * s.licence)}
                   for g in sorted(groups, key=lambda g: -g["hours"])],
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample_files() -> dict:
    return sample.files()


@app.post("/api/review")
def review(body: Review) -> dict:
    result, about = study(body)
    s = body.settings
    booked = [g["workshop"] for g in result["groups"] if g["workshop"]]
    hold = [w for w in booked if w["verdict"] == "hold"]
    return {
        **about, "groups": result["groups"], "hidden": result["hidden"], "settings": s,
        "links": LINKS, "actions": {k: v[1] for k, v in ACTIONS.items()},
        "headline": {
            "groups": len(result["groups"]),
            "action": sum(g["state"] in ("stalled", "slipping", "unsafe") for g in result["groups"]),
            "training": sum(g["first_break"] == "skill" for g in result["groups"]),
            "booked": len(booked), "hold": len(hold),
            "booked_hours": sum(w["hours"] for w in booked), "booked_days": sum(w["days"] for w in booked),
            "hold_hours": sum(w["hours"] for w in hold), "hold_days": sum(w["days"] for w in hold)},
        "plan": make_plan(result["groups"], s.hours, s.days, s.weeks, body.must),
        "money": money(result, s),
    }


@app.post("/api/idea")
def idea(body: Idea) -> dict:
    if body.action not in ACTIONS:
        raise HTTPException(422, "No such action")
    return check_idea(pick(study(body)[0]["groups"], body.group), body.action)


@app.post("/api/note")
def draft(body: Note, request: Request) -> dict:
    group = pick(study(body)[0]["groups"], body.group)
    if not group["steps"]:
        raise HTTPException(409, "Nothing to ask for: this group has no open step")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:64]
    return note.write(group, visitor)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
