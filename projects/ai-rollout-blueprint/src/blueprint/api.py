from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine

app = FastAPI(title="Rollout blueprint", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


class Scenario(BaseModel):
    changes: dict[str, dict[str, bool | str]] = Field(default_factory=dict, max_length=10)
    ask: str = Field("film", max_length=20)


class SignOff(Scenario):
    approver: str = Field("", max_length=80)


@app.middleware("http")
async def size_limit(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > 8000:
        from fastapi.responses import JSONResponse

        return JSONResponse({"detail": "request too large"}, status_code=413)
    return await call_next(request)


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/plan")
def make_plan(s: Scenario):
    try:
        return engine.plan(s.changes, s.ask)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/blueprint")
def make_blueprint(s: SignOff):
    try:
        return {"markdown": engine.blueprint(s.changes, s.ask, s.approver)}
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
