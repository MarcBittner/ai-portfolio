import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from . import analysis
from .warehouse import Warehouse

WEB = Path(__file__).parent / "web"
app = FastAPI(title="family-phone-churn-desk")
wh = Warehouse()
lock = threading.Lock()


def state() -> dict:
    return {"numbers": analysis.numbers(wh), "bridge": analysis.bridge(wh), "channels": analysis.channels(wh),
            "cohorts": analysis.cohorts(wh), "runs": wh.runs, "dimensions": analysis.DIMENSIONS}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def get_state():
    with lock:
        return state()


@app.get("/api/why/{dimension}")
def get_why(dimension: str):
    with lock:
        try:
            return analysis.why(wh, dimension)
        except KeyError:
            raise HTTPException(404, "unknown dimension") from None


@app.get("/api/family/{name}")
def get_family(name: str):
    with lock:
        rows = analysis.family(wh, name)
    if not rows:
        raise HTTPException(404, "unknown family")
    return rows


@app.post("/api/run")
def run(broken: bool = False):
    with lock:
        wh.run(broken)
        return state()


@app.post("/api/reset")
def reset():
    with lock:
        wh.reset()
        return state()


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/app.js")
def script():
    return FileResponse(WEB / "app.js", media_type="text/javascript")
