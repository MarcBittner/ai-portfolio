from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .core import DRILLS, MAX_REPS, Rejected
from .store import Conflict, Store

STATIC = Path(__file__).parent / "static"
KEY = r"^[A-Za-z0-9-]{8,64}$"

app = FastAPI(title="Drill Rep Film")
store = Store()


class Rep(BaseModel):
    t: float = Field(ge=0, le=600, allow_inf_nan=False)
    points: int = Field(ge=0, le=9)
    missed: list[str] = Field(default_factory=list, max_length=8)


class Session(BaseModel):
    id: str = Field(pattern=KEY)
    drill: str = Field(max_length=40)
    athlete: str = Field(min_length=1, max_length=30)
    duration: float = Field(gt=0, le=600, allow_inf_nan=False)
    reps: list[Rep] = Field(max_length=MAX_REPS)


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/drills")
def drills():
    return list(DRILLS.values())


@app.get("/api/sessions")
def sessions(x_desk: str = Header(pattern=KEY)):
    return store.list(x_desk)


@app.post("/api/sessions")
def add(session: Session, x_desk: str = Header(pattern=KEY)):
    try:
        row, duplicate = store.add(x_desk, session.model_dump(), datetime.now(UTC).date().isoformat())
    except Conflict as e:
        raise HTTPException(409, str(e)) from e
    except Rejected as e:
        raise HTTPException(422, str(e)) from e
    return {**row, "duplicate": duplicate}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
