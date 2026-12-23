import threading
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from relnotes import rules
from relnotes.data import sample

WEB = Path(__file__).resolve().parents[2] / "web"
app = FastAPI(title="Release train notes desk")
lock = threading.Lock()
state = sample(date.today())


class Draft(BaseModel):
    text: str = Field(max_length=5000)


def find(kind: str, key: str) -> dict:
    for item in state[kind]:
        if item["id"] == key:
            return item
    raise HTTPException(404, f"No such item: {key}")


def open_feature(fid: str) -> dict:
    f = find("features", fid)
    if find("releases", f["release"])["published"]:
        raise HTTPException(409, "This release is published and locked")
    return f


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/board")
def get_board():
    with lock:
        return rules.board(state, date.today())


@app.post("/api/reset")
def reset():
    with lock:
        state.update(sample(date.today()))
        return rules.board(state, date.today())


@app.post("/api/features/{fid}/built")
def built(fid: str):
    with lock:
        open_feature(fid)["build_days"] = 0
        return rules.board(state, date.today())


@app.post("/api/features/{fid}/checks/{check}")
def tick(fid: str, check: str):
    with lock:
        f = open_feature(fid)
        if check not in rules.CHECKS:
            raise HTTPException(404, f"No such check: {check}")
        if f["build_days"]:
            raise HTTPException(409, "Finish the build before signing off")
        if check not in f["checks"]:
            f["checks"].append(check)
        return rules.board(state, date.today())


@app.post("/api/features/{fid}/unblock")
def unblock(fid: str):
    with lock:
        open_feature(fid)["blocker"] = None
        return rules.board(state, date.today())


@app.post("/api/features/{fid}/move")
def move(fid: str):
    with lock:
        f = open_feature(fid)
        later = [r for r in state["releases"] if rules.order(r["id"]) > rules.order(f["release"])]
        if not later:
            raise HTTPException(409, "There is no later release to move it to")
        f["release"] = later[0]["id"]
        return rules.board(state, date.today())


@app.post("/api/releases/{rid}/publish")
def publish(rid: str):
    with lock:
        current = next((r for r in rules.board(state, date.today())["releases"] if r["id"] == rid), None)
        if current is None:
            raise HTTPException(404, f"No such item: {rid}")
        if current["verdict"] != "Go":
            raise HTTPException(409, f"Cannot publish: {current['not_ready']} items are not ready")
        release = find("releases", rid)
        release["published"] = rules.notes(release, state["features"])
        return rules.board(state, date.today())


@app.get("/api/releases/{rid}/preview")
def preview(rid: str):
    with lock:
        release = find("releases", rid)
        return release["published"] or rules.notes(release, state["features"])


@app.post("/api/releases/{rid}/check-draft")
def check_draft(rid: str, draft: Draft):
    with lock:
        find("releases", rid)
        return rules.check_draft(state, rid, draft.text, date.today())


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
