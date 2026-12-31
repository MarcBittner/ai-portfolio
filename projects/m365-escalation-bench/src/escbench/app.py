from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from escbench import desk

app = FastAPI(title="Escalation bench", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"


class Diagnosis(BaseModel):
    cause: str = Field(max_length=40)
    seen: list[str] = Field(default=[], max_length=10)


class Resolution(Diagnosis):
    fix: str = Field(max_length=40)


@app.exception_handler(desk.Refused)
def refused(_, e):
    return JSONResponse({"detail": str(e)}, status_code=409)


def found(fn, *a):
    try:
        return fn(*a)
    except (KeyError, StopIteration):
        raise HTTPException(404, "No such ticket, check, cause or fix.") from None


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/api/queue")
def queue(closed: str = ""):
    return desk.queue(set(closed.split(",")))


@app.get("/api/tickets/{tid}")
def ticket(tid: str):
    return found(desk.ticket, tid)


@app.get("/api/tickets/{tid}/checks/{cid}")
def check(tid: str, cid: str):
    return found(desk.check, tid, cid)


@app.post("/api/tickets/{tid}/diagnose")
def diagnose(tid: str, d: Diagnosis):
    return found(desk.diagnose, tid, d.cause, d.seen)


@app.post("/api/tickets/{tid}/resolve")
def resolve(tid: str, r: Resolution):
    return found(desk.resolve, tid, r.cause, r.fix, r.seen)
