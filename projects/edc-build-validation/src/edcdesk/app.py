import re
import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .engine import Refused, Study

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 200

app = FastAPI(title="Study database build and validation desk")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
_sessions: "OrderedDict[str, Study]" = OrderedDict()
_lock = threading.Lock()


class Action(BaseModel):
    user: str = Field("dana", max_length=20)
    check: str = Field("", max_length=8)
    query: str = Field("", max_length=8)
    value: str = Field("", max_length=200)
    reason: str = Field("", max_length=300)
    text: str = Field("", max_length=20000)


def study(sid):
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", sid or ""):
        raise HTTPException(400, "Missing visitor id.")
    if sid not in _sessions:
        _sessions[sid] = Study()
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    _sessions.move_to_end(sid)
    return _sessions[sid]


@app.middleware("http")
async def no_store(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(x_visitor: str = Header("")):
    with _lock:
        return study(x_visitor).state()


@app.post("/api/{name}")
def act(name: str, body: Action, x_visitor: str = Header("")):
    with _lock:
        if name == "reset":
            _sessions.pop(x_visitor, None)
            return {"state": study(x_visitor).state()}
        s = study(x_visitor)
        calls = {
            "validate": lambda: s.run_validation(body.user),
            "rebuild": lambda: s.rebuild(body.user, body.check),
            "golive": lambda: s.go_live(body.user),
            "answer": lambda: s.answer(body.user, body.query, body.value, body.reason),
            "close": lambda: s.close(body.user, body.query),
            "load": lambda: s.load_lab(body.user, body.text),
            "amend": lambda: s.amend(body.user),
            "snapshot": lambda: s.take_snapshot(body.user),
        }
        if name not in calls:
            raise HTTPException(404, "Unknown action.")
        try:
            result = calls[name]()
        except Refused as e:
            return JSONResponse({"detail": str(e)}, status_code=409)
        return {"result": result, "state": s.state()}


@app.get("/api/transfer-file")
def transfer_file(visitor: str = ""):
    with _lock:
        snap = study(visitor).snapshot
    if not snap:
        raise HTTPException(404, "No snapshot yet.")
    return Response(snap["file"], media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="af01-snapshot.csv"'})
