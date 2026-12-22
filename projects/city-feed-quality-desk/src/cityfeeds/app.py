from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from .platform import ROLES, Platform

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.platform = Platform()
    yield
    app.state.platform.close()


app = FastAPI(title="City feed quality desk", lifespan=lifespan)


def _do(action):
    try:
        return action()
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    return app.state.platform.state()


@app.post("/api/next-hour")
def next_hour():
    _do(app.state.platform.next_hour)
    return state()


@app.post("/api/approve-mapping")
def approve_mapping():
    _do(app.state.platform.approve_mapping)
    return state()


@app.post("/api/reset")
def reset():
    app.state.platform.reset()
    return state()


@app.get("/api/lineage")
def lineage():
    return app.state.platform.lineage()


@app.get("/api/roles")
def roles():
    return list(ROLES)


@app.get("/api/calls")
def calls(zone: str, role: str):
    return _do(lambda: app.state.platform.calls(zone, role))


@app.get("/api/audit")
def audit():
    return app.state.platform.audit
