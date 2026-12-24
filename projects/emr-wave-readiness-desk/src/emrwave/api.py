from pathlib import Path
from threading import Lock

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .engine import Desk, Refused

app = FastAPI(title="emr-wave-readiness-desk")
desk = Desk()
lock = Lock()
PAGE = Path(__file__).parent / "static" / "index.html"


class Action(BaseModel):
    target: str = Field("", max_length=80)
    reason: str = Field("", max_length=200)


@app.exception_handler(Refused)
def refused(_, error: Refused):
    return JSONResponse({"detail": str(error)}, status_code=error.status)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/summary")
def summary():
    with lock:
        return desk.summary()


@app.get("/api/clinics/{clinic_id}")
def clinic(clinic_id: str):
    with lock:
        return desk.detail(clinic_id)


@app.post("/api/clinics/{clinic_id}/go-live")
def go_live(clinic_id: str):
    with lock:
        return desk.go_live(clinic_id)


@app.post("/api/clinics/{clinic_id}/{action}")
def act(clinic_id: str, action: str, body: Action):
    with lock:
        return desk.act(clinic_id, action, body.target, body.reason)


@app.post("/api/reset")
def reset():
    with lock:
        desk.reset()
        return desk.summary()
