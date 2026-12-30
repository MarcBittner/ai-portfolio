from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import engine

app = FastAPI(title="Reader recommendation cutover desk")
PAGE = Path(__file__).parent / "static" / "index.html"
engine.review()


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    return {"faults": engine.FAULTS, "examples": engine.examples(), "books": len(engine.W.books), "readers": len(engine.W.readers)}


def _call(fn, *args):
    try:
        return fn(*args)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/review")
def review(social: bool = True, realtime: bool = True, learned: bool = True, fault: str = "none", active: int = 0, lapsed: int = 0, new: int = 0):
    out = _call(engine.review, social, realtime, learned, fault)
    return {**out, "rollout": _call(engine.rollout, {"active": active, "lapsed": lapsed, "new": new}, out["groups"])}


@app.get("/api/reader/{rid}")
def reader(rid: int, social: bool = True, realtime: bool = True, learned: bool = True, fault: str = "none"):
    if fault not in engine.FAULTS:
        raise HTTPException(422, "unknown fault")
    return _call(engine.reader, rid, social, realtime, learned, fault)


@app.get("/api/ab")
def ab(users: int = 4000, base: float = 0.08, lift: float = 0.05):
    return _call(engine.ab_read, users, base, lift)
