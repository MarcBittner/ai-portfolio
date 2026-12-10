from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import llm
from .fleet import Store
from .plan import PlanError, plan, safe_request
from .plan import Request as EnvRequest

STATIC = Path(__file__).parent / "static"
MAX_NOTES = 30
SAMPLES = {
    "pricing": {"title": "Engineer changes card pricing", "branch": "feature/live-card-value", "requester": "engineer", "hours": 8,
                "data": "masked-clone", "files": ["services/pricing/model.py", "services/api/routes/value.py"]},
    "agent": {"title": "AI agent changes loan terms, asks for 12 hours", "branch": "agent/loan-terms", "requester": "agent",
              "hours": 12, "data": "masked-clone", "files": ["db/migrations/0042_loan_terms.sql", "services/lending/terms.py"]},
    "rawdata": {"title": "Search bug, asks for real customer data", "branch": "fix/search-ranking", "requester": "engineer",
                "hours": 24, "data": "raw-clone", "files": ["services/search/rank.py"]},
}

app = FastAPI(title="branch-environment-planner", docs_url=None, redoc_url=None)
store = Store()


class EnvIn(BaseModel):
    branch: str
    files: list[str] = Field(max_length=100)
    requester: str = "engineer"
    hours: int = 8
    data: str = "masked-clone"

    def to_request(self) -> EnvRequest:
        return EnvRequest(self.branch, tuple(f.strip() for f in self.files if f.strip()), self.requester, self.hours, self.data)


class CreateIn(EnvIn):
    session: str = Field(max_length=64)


class ActIn(BaseModel):
    session: str = Field(max_length=64)
    id: str = ""
    hours: int = 4


class TextIn(BaseModel):
    text: str = Field(min_length=3, max_length=600)


@app.exception_handler(PlanError)
async def _plan_error(_: Request, exc: PlanError):
    return JSONResponse({"error": str(exc)}, status_code=400)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples():
    return SAMPLES


def _with_safe(req: EnvRequest) -> dict:
    p = plan(req)
    if not p["allowed"]:
        s = safe_request(req)
        p["safe"] = {"hours": s.hours, "data": s.data}
    return p


@app.post("/api/plan")
def make_plan(body: EnvIn):
    return _with_safe(body.to_request())


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return fwd.split(",")[0].strip()


@app.post("/api/read")
def read(body: TextIn, request: Request):
    return llm.read_request(body.text, _visitor(request))


@app.post("/api/note")
def note(body: CreateIn, request: Request):
    fleet = store.get(body.session)
    if fleet.notes >= MAX_NOTES:
        raise HTTPException(429, "model limit reached for this session")
    fleet.notes += 1
    return llm.note(plan(body.to_request()), _visitor(request))


@app.get("/api/fleet")
def fleet_state(session: str):
    return store.get(session[:64]).state()


@app.post("/api/create")
def create(body: CreateIn):
    fleet = store.get(body.session)
    fleet.create(body.to_request())
    return fleet.state()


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


@app.post("/api/sweep")
def sweep(body: ActIn):
    fleet = store.get(body.session)
    fleet.sweep()
    return fleet.state()
