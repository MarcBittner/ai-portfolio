from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import analysis, brief, db

STATIC = Path(__file__).parent / "static"

db.reset()
app = FastAPI(title="Driverless readiness review")


class Outcome(BaseModel):
    outcome: str
    reason: str = Field(max_length=500)


class Mitigation(BaseModel):
    action: str
    note: str = Field(default="", max_length=300)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def state():
    with db.connect() as con:
        return {"candidate": db.CANDIDATE, "previous": db.PREVIOUS, "scenarios": analysis.scenarios(con),
                "risks": analysis.risks(con), "odd": analysis.odd(con), "roadmap": analysis.roadmap(con),
                "mitigations": analysis.MITIGATIONS}


def _call(fn, *args):
    try:
        with db.connect() as con:
            return fn(con, *args)
    except KeyError:
        raise HTTPException(404, "No such scenario")
    except analysis.Refused as e:
        raise HTTPException(409, str(e))


@app.get("/api/scenarios/{sid}/investigation")
def investigation(sid: str):
    return _call(analysis.investigate, sid)


@app.post("/api/scenarios/{sid}/outcome")
def outcome(sid: str, body: Outcome):
    _call(analysis.record, sid, body.outcome, body.reason)
    return state()


@app.post("/api/risks/{sid}/mitigation")
def mitigation(sid: str, body: Mitigation):
    _call(analysis.mitigate, sid, body.action, body.note)
    return state()


@app.post("/api/readout")
def readout(request: Request):
    with db.connect() as con:
        risks, odd = analysis.risks(con), analysis.odd(con)
    return brief.write(risks, odd, request.client.host if request.client else "")


@app.post("/api/reset")
def reset():
    db.reset()
    return state()


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
