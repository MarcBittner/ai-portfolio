from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import assist, evals, release
from . import env as envs
from .library import SCENARIOS, card

STATIC = Path(__file__).parent / "static"
MAX_MODEL_CALLS = 20

app = FastAPI(title="self-serve-demo-environments", docs_url=None, redoc_url=None)
store = envs.Store()


class EnvIn(BaseModel):
    session: str = Field(max_length=64)
    user: str = Field(min_length=1, max_length=40)
    purpose: str
    scenarios: list[str] = Field(max_length=8)
    hours: int
    gpu_approver: str = Field(default="", max_length=40)

    def to_request(self) -> envs.Request:
        return envs.Request(self.user, self.purpose, tuple(self.scenarios), self.hours, self.gpu_approver)


class ActIn(BaseModel):
    session: str = Field(max_length=64)
    id: str = ""
    hours: int = 4


class NotesIn(BaseModel):
    session: str = Field(max_length=64)
    text: str = Field(min_length=3, max_length=600)


@app.exception_handler(envs.EnvError)
async def _env_error(_: Request, exc: envs.EnvError):
    return JSONResponse({"error": str(exc)}, status_code=400)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/library")
def library():
    return {"scenarios": [card(s) for s in SCENARIOS.values()], "purposes": envs.PURPOSES}


@app.post("/api/prepare")
def prepare(body: NotesIn, request: Request):
    fleet = store.get(body.session)
    if fleet.model_calls >= MAX_MODEL_CALLS:
        raise HTTPException(429, "model limit reached for this session")
    fleet.model_calls += 1
    fwd = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return assist.prepare(body.text, fwd.split(",")[0].strip())


@app.post("/api/plan")
def plan(body: EnvIn):
    return store.get(body.session).plan(body.to_request())


@app.post("/api/create")
def create(body: EnvIn):
    fleet = store.get(body.session)
    fleet.create(body.to_request())
    return fleet.state()


@app.get("/api/fleet")
def fleet_state(session: str):
    return store.get(session[:64]).state()


@app.post("/api/teardown")
def teardown(body: ActIn):
    fleet = store.get(body.session)
    fleet.teardown(body.id)
    return fleet.state()


@app.post("/api/advance")
def advance(body: ActIn):
    fleet = store.get(body.session)
    fleet.advance(body.hours)
    return fleet.state()


@app.get("/api/release")
def release_view(fixed: str = ""):
    return {"release": release.RELEASE, "rows": release.readiness(set(fixed.split(",")))}


@app.get("/api/pr/{name}")
def pull_request(name: str):
    if name not in release.PULL_REQUESTS:
        raise HTTPException(404, "no such sample")
    return release.review(release.PULL_REQUESTS[name])


@app.get("/api/eval")
def eval_view():
    return evals.run()
