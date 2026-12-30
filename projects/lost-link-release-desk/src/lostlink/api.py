from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import access, engine

app = FastAPI(title="Lost-link release desk", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "web" / "index.html"


class Plan(BaseModel):
    release: str = "cutoff"
    wave: int = 2
    window: int = 10
    guard: bool = True
    respect: bool = True
    halt: bool = True


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/start")
def start():
    return {"stations": engine.STATIONS, "releases": engine.RELEASES, "policy": access.SAMPLE}


@app.post("/api/rollout")
def rollout(plan: Plan):
    try:
        return engine.rollout(**plan.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e)) from None


@app.post("/api/access")
async def check_access(request: Request):
    body = await request.body()
    if len(body) > 8000:
        return JSONResponse({"detail": "policy: at most 8000 characters"}, 413)
    try:
        import json

        return access.check(json.loads(body))
    except (ValueError, RecursionError) as e:
        return JSONResponse({"detail": str(e)}, 422)
