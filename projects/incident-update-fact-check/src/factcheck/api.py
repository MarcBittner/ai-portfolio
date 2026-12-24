import threading
from collections import OrderedDict
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai
from .store import Refused, Store, stale, view

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="incident-update-fact-check")
SESSIONS = 300
sessions: OrderedDict[str, Store] = OrderedDict()
sessions_lock = threading.Lock()


def store_for(x_session: Annotated[str, Header(max_length=64)] = "") -> Store:
    """Each browser tab sends its own id and gets its own copy. The least recently used copy is dropped."""
    with sessions_lock:
        store = sessions.pop(x_session, None) or Store()
        sessions[x_session] = store
        if len(sessions) > SESSIONS:
            sessions.popitem(last=False)
        return store


Mine = Annotated[Store, Depends(store_for)]


class To(BaseModel):
    audience: Literal["status_page", "customers", "leadership"]


class Update(To):
    text: str = Field(min_length=1, max_length=2000)


@app.exception_handler(Refused)
def refused(_: Request, e: Refused):
    return JSONResponse({"detail": e.detail, "findings": e.findings}, e.status)


def current(store: Store) -> dict:
    return view(store.snapshot())


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state(store: Mine):
    return current(store)


@app.post("/api/reset")
def reset(store: Mine):
    store.reset()
    return current(store)


@app.post("/api/incidents/{incident_id}/check")
def check(incident_id: str, body: Update, store: Mine):
    return {"findings": store.check(incident_id, body.audience, body.text)}


@app.post("/api/incidents/{incident_id}/draft")
def draft(incident_id: str, body: To, store: Mine):
    store.check(incident_id, body.audience, "-")
    snap = store.snapshot()
    wrong = stale(snap, incident_id, body.audience)
    return ai.draft(snap, incident_id, body.audience, bool(wrong))


@app.post("/api/incidents/{incident_id}/publish")
def publish(incident_id: str, body: Update, store: Mine):
    store.publish(incident_id, body.audience, body.text)
    return {"outcome": "sent"}


@app.post("/api/incidents/{incident_id}/retry")
def retry(incident_id: str, store: Mine):
    return {"outcome": store.retry(incident_id)}


@app.post("/api/incidents/{incident_id}/reading")
def reading(incident_id: str, store: Mine):
    return {"note": store.reading(incident_id)}


@app.post("/api/incidents/{incident_id}/signoff")
def signoff(incident_id: str, body: Update, store: Mine):
    store.signoff(incident_id, body.audience, body.text)
    return {"outcome": "signed"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
