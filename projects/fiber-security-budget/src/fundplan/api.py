from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .data import BUDGET, BUDGET_MAX, LIMIT, PROJECTS, RISKS, STAFF_PER_YEAR, YEARS
from .plan import BY_ID, PROPOSED, run
from .sim import RUNS

STATIC = Path(__file__).parent / "static"
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


class Choice(BaseModel):
    budget: int = Field(ge=0, le=BUDGET_MAX)
    order: list[str] | None = Field(default=None, max_length=len(PROJECTS))
    leave_out: list[str] = Field(default_factory=list, max_length=len(PROJECTS))


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src data:; frame-ancestors 'none'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    return {"projects": PROJECTS, "risks": RISKS, "budget": BUDGET, "budget_max": BUDGET_MAX,
            "years": YEARS, "staff": STAFF_PER_YEAR, "limit": LIMIT, "runs": RUNS, "proposed": PROPOSED}


def check_order(order):
    if sorted(order) != sorted(BY_ID):
        raise HTTPException(422, "The order must list each project once.")
    for i, pid in enumerate(order):
        if any(n not in order[:i] for n in BY_ID[pid]["needs"]):
            raise HTTPException(422, f"“{BY_ID[pid]['name']}” cannot come before what it needs.")


@app.post("/api/plan")
def plan(choice: Choice):
    if choice.order is not None:
        check_order(choice.order)
    if any(p not in BY_ID for p in choice.leave_out):
        raise HTTPException(422, "Unknown project.")
    return run(choice.budget, choice.order, choice.leave_out)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/{name}")
def asset(name: str):
    if name not in ("app.js", "style.css"):
        raise HTTPException(404, "Not found.")
    return FileResponse(STATIC / name)
