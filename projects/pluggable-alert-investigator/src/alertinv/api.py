from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from alertinv import agent, connectors, narrate
from alertinv.schema import ingest
from alertinv.store import Store

app = FastAPI(title="pluggable-alert-investigator")
CONNECTORS = connectors.discover()
ORDER = ["identity", "endpoint", "cloud", "files"]
MAX_SESSIONS = 200


class Session:
    def __init__(self) -> None:
        self.store = Store()
        self.connected: dict[str, dict] = {}
        self.notes: dict[str, str] = {}
        self.connect("identity")

    def connect(self, name: str) -> dict:
        connector = CONNECTORS[name]
        records = connector.sample()
        good, bad = ingest(connector, records)
        new = self.store.add(good)
        self.connected[name] = {"received": len(records), "new": new, "duplicates": len(good) - new, "quarantined": len(bad)}
        return self.connected[name]


SESSIONS: OrderedDict[str, Session] = OrderedDict()


def session(sid: str) -> Session:
    if sid not in SESSIONS:
        SESSIONS[sid] = Session()
        while len(SESSIONS) > MAX_SESSIONS:
            SESSIONS.popitem(last=False)
    SESSIONS.move_to_end(sid)
    return SESSIONS[sid]


class Name(BaseModel):
    source: str


class Case(BaseModel):
    id: str


class Note(BaseModel):
    id: str
    meaning: str = Field(default="our company VPN exit", min_length=3, max_length=80)


def known_source(name: str) -> str:
    if name not in CONNECTORS:
        raise HTTPException(404, "unknown source")
    return name


def known_alert(alert_id: str) -> agent.Alert:
    if alert_id not in agent.ALERTS:
        raise HTTPException(404, "unknown alert")
    return agent.ALERTS[alert_id]


def state(s: Session) -> dict:
    return {
        "sources": [{"name": n, "title": c.title, "category": c.category, "answers": c.answers, "connected": n in s.connected,
                     "stats": s.connected.get(n), "events": s.store.count(n)}
                    for n, c in sorted(CONNECTORS.items(), key=lambda kv: ORDER.index(kv[0]) if kv[0] in ORDER else len(ORDER))],
        "alerts": [{"id": a.id, "title": a.title} for a in agent.ALERTS.values()],
        "notes": s.notes,
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": "0.1.0", "connectors": len(CONNECTORS)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/state")
def get_state(x_session: str = Header(default="anon")) -> dict:
    return state(session(x_session[:64]))


@app.post("/api/connect")
def connect(body: Name, x_session: str = Header(default="anon")) -> dict:
    s = session(x_session[:64])
    s.connect(known_source(body.source))
    return state(s)


@app.get("/api/connector/{name}")
def code(name: str) -> dict:
    return {"file": f"connectors/{known_source(name)}.py", "code": connectors.source_of(name)}


@app.post("/api/redeliver")
def redeliver(body: Name, x_session: str = Header(default="anon")) -> dict:
    """The vendor sends the same batch again, plus one record whose format has changed."""
    s = session(x_session[:64])
    name = known_source(body.source)
    if name not in s.connected:
        raise HTTPException(409, "connect the source first")
    connector = CONNECTORS[name]
    records = connector.sample()
    changed = dict(records[0])
    renamed = next(iter(changed))
    changed[renamed + "_v2"] = changed.pop(renamed)
    good, bad = ingest(connector, [*records, changed])
    new = s.store.add(good)
    return {"received": len(records) + 1, "new": new, "duplicates": len(good) - new, "quarantined": bad}


@app.post("/api/investigate")
def investigate(body: Case, x_session: str = Header(default="anon")) -> dict:
    s = session(x_session[:64])
    result = agent.investigate(known_alert(body.id), s.store, set(s.connected), s.notes, x_session[:64])
    return result | {"summary": narrate.draft(result)}


@app.post("/api/summary")
def summary(body: Case, x_session: str = Header(default="anon")) -> dict:
    """Separate from the investigation so the verdict never waits for the model."""
    s = session(x_session[:64])
    result = agent.investigate(known_alert(body.id), s.store, set(s.connected), s.notes, use_model=False)
    return narrate.summarise(result, x_session[:64])


@app.post("/api/feedback")
def feedback(body: Note, x_session: str = Header(default="anon")) -> dict:
    s = session(x_session[:64])
    s.notes[known_alert(body.id).ip] = body.meaning
    return state(s)


@app.post("/api/reset")
def reset(x_session: str = Header(default="anon")) -> dict:
    SESSIONS.pop(x_session[:64], None)
    return state(session(x_session[:64]))
