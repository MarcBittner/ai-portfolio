from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import core

app = FastAPI(title="Player account integration hub")
STATIC = Path(__file__).parent / "static"


class Player(BaseModel):
    full_name: str = ""
    dob: str = "1990-01-01"
    ssn_last4: str = ""
    email: str = ""
    phone: str = ""
    state: str = ""
    player_ref: str = ""


@app.get("/health")
def health():
    return {"status": "ok", "services": len(core.SERVICES)}


@app.get("/api/services")
def services():
    return [s.__dict__ | {"requires": sorted(core.REQUIRED[s.id])} for s in core.SERVICES]


@app.get("/api/samples")
def samples():
    return core.SAMPLES


@app.post("/api/signup")
def signup(p: Player):
    try:
        core.age_on(p.dob)
    except ValueError:
        return JSONResponse({"error": "dob must be YYYY-MM-DD"}, status_code=422)
    return core.signup(p.model_dump())


@app.get("/api/changes")
def changes():
    return [{"key": k, "stakeholder": v[0], "ask": v[1]} for k, v in core.CHANGES.items()]


@app.get("/api/changes/{key}")
def change(key: str):
    try:
        return core.change_check(key)
    except KeyError:
        raise HTTPException(404, "unknown change") from None


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
