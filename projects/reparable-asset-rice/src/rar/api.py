import uuid
from collections import OrderedDict

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field

from rar.local import LocalStore
from rar.scripts import AS_OF, ROOT

app = FastAPI(title="Repairable asset RICE workbench")
SESSIONS: "OrderedDict[str, LocalStore]" = OrderedDict()
OBJECTS = {"conversion": "04_package.sql", "interface": "04_package.sql", "report": "04_package.sql", "extension": "03_extension.sql", "schema": "01_schema.sql"}


class Feed(BaseModel):
    line: str = Field(max_length=200)


def store(session):
    if session not in SESSIONS:
        raise HTTPException(404, "session expired: reload the page")
    SESSIONS.move_to_end(session)
    return SESSIONS[session]


def state(s):
    return {"engine": s.engine, "as_of": AS_OF, **s.snapshot()}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index():
    return (ROOT / "web" / "index.html").read_text()


@app.get("/api/source/{kind}", response_class=PlainTextResponse)
def source(kind: str):
    if kind not in OBJECTS:
        raise HTTPException(404, "no such object")
    return (ROOT / "db" / OBJECTS[kind]).read_text()


@app.post("/api/session")
def new_session():
    key = uuid.uuid4().hex
    SESSIONS[key] = LocalStore()
    while len(SESSIONS) > 100:
        SESSIONS.popitem(last=False)
    return {"session": key, **state(SESSIONS[key])}


@app.post("/api/convert")
def convert(x_session: str = Header()):
    s = store(x_session)
    s.convert()
    return state(s)


@app.post("/api/feed")
def feed(body: Feed, x_session: str = Header()):
    s = store(x_session)
    result = s.apply_feed(body.line)
    return {"result": result, **state(s)}
