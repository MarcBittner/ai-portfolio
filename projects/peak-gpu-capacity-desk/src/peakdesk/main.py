from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from .planner import plan
from .sample import JOBS, POOLS, SERVICES_CSV
from .schema import PlanRequest

app = FastAPI(title="Peak Capacity Desk", docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


@app.middleware("http")
async def no_store(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/", response_class=HTMLResponse)
def page() -> str:
    return PAGE.read_text()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return {"services_csv": SERVICES_CSV, "pools": [p.model_dump() for p in POOLS],
            "jobs": [j.model_dump() for j in JOBS]}


@app.post("/api/plan")
def make_plan(request: PlanRequest) -> dict:
    try:
        return plan(request)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
