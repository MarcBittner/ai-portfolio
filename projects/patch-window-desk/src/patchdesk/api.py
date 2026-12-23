from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .store import Desk, Refused
from .update import weekly

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="patch-window-desk")
desk = Desk()


class Window(BaseModel):
    date: str


class Milestone(BaseModel):
    text: str


@app.exception_handler(Refused)
def refused(_, exc: Refused):
    return JSONResponse({"detail": str(exc)}, status_code=409)


def act(fn, *args):
    fn(*args)
    return desk.state()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state():
    return desk.state()


@app.post("/api/reset")
def reset():
    return act(desk.reset)


@app.post("/api/plan")
def plan():
    return act(desk.plan)


@app.post("/api/servers/{sid}/window")
def window(sid: str, body: Window):
    try:
        return act(desk.set_window, sid, body.date)
    except ValueError:
        raise HTTPException(422, "Pick a date.") from None


@app.post("/api/servers/{sid}/patched")
def patched(sid: str):
    return act(desk.patched, sid)


@app.post("/api/rescan")
def rescan():
    return act(desk.rescan)


@app.post("/api/items/{iid}/close")
def close(iid: str):
    return act(desk.close, iid)


@app.post("/api/items/{iid}/milestone")
def milestone(iid: str, body: Milestone):
    return act(desk.milestone, iid, body.text[:200])


@app.post("/api/image/checks")
def checks():
    return act(desk.run_checks)


@app.post("/api/image/fix")
def fix():
    return act(desk.fix_repo)


@app.post("/api/image/promote")
def promote():
    return act(desk.promote)


@app.post("/api/update")
def update():
    return weekly(desk.facts())


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
