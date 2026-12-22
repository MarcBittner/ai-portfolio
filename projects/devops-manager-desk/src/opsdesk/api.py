import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import notes, readiness
from .state import Desk

app = FastAPI(title="DevOps manager desk")
desk = Desk()


class Week(BaseModel):
    engineer: str


class ActionChange(BaseModel):
    owner: str | None = None
    done: bool | None = None


class NewAction(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    owner: str
    service: str


class Files(BaseModel):
    manifest: str = Field(max_length=20000)
    terraform: str = Field(max_length=20000)


class Goal(BaseModel):
    engineer: str
    title: str = Field(min_length=3, max_length=120)


class Progress(BaseModel):
    progress: int = Field(ge=0, le=100)


class Saved(BaseModel):
    text: str = Field(min_length=3, max_length=3000)


def known_engineer(eid: str) -> str:
    try:
        desk.engineer(eid)
    except KeyError:
        raise HTTPException(404, "Unknown engineer") from None
    return eid


def known_service(name: str) -> str:
    if name not in desk.files:
        raise HTTPException(404, "Unknown service")
    return name


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/desk")
def snapshot():
    return desk.snapshot()


@app.post("/api/reset")
def reset():
    desk.reset()
    return desk.snapshot()


@app.put("/api/rotation/{week}")
def set_week(week: int, body: Week):
    with desk.lock:
        if not 1 <= week <= len(desk.rotation):
            raise HTTPException(404, "Unknown week")
        desk.rotation[week - 1] = known_engineer(body.engineer)
    return desk.snapshot()


@app.patch("/api/actions/{aid}")
def change_action(aid: int, body: ActionChange):
    with desk.lock:
        try:
            a = desk.action(aid)
        except KeyError:
            raise HTTPException(404, "Unknown action") from None
        owner = known_engineer(body.owner) if body.owner else a["owner"]
        if body.done and not owner:
            raise HTTPException(409, "Give the action an owner before closing it")
        a["owner"] = owner
        if body.done is not None:
            a["done"] = body.done
    return desk.snapshot()


@app.post("/api/actions")
def new_action(body: NewAction):
    desk.add_action(body.title, known_engineer(body.owner), f"Readiness: {known_service(body.service)}")
    return desk.snapshot()


@app.get("/api/services/{name}/files")
def files(name: str):
    return desk.files[known_service(name)]


@app.post("/api/services/{name}/review")
def review(name: str, body: Files):
    with desk.lock:
        desk.files[known_service(name)] = body.model_dump()
    return {**readiness.review(body.manifest, body.terraform), "desk": desk.snapshot()}


@app.post("/api/goals")
def add_goal(body: Goal):
    with desk.lock:
        known_engineer(body.engineer)
        if len(desk.goals) >= 50:
            raise HTTPException(409, "Too many goals. Press Reset data.")
        desk.goals.append({"id": max(g["id"] for g in desk.goals) + 1, "engineer": body.engineer,
                           "title": body.title, "progress": 0})
    return desk.snapshot()


@app.patch("/api/goals/{gid}")
def goal_progress(gid: int, body: Progress):
    with desk.lock:
        for g in desk.goals:
            if g["id"] == gid:
                g["progress"] = body.progress
                return desk.snapshot()
    raise HTTPException(404, "Unknown goal")


@app.post("/api/engineers/{eid}/one-on-one/draft")
def draft(eid: str, request: Request):
    with desk.lock:
        facts = desk.facts(known_engineer(eid))
    visitor = request.client.host if request.client else ""
    return notes.prepare(facts, visitor)


@app.post("/api/engineers/{eid}/one-on-one")
def save(eid: str, body: Saved):
    with desk.lock:
        known_engineer(eid)
        desk.one_on_ones = [{"engineer": eid, "text": body.text}, *desk.one_on_ones][:30]
    return desk.snapshot()


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(dist / "index.html")
