from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from .handover import files
from .report import report, suggest
from .sample import SCENARIO
from .schema import Scenario

app = FastAPI(title="Gateway Cutover Desk", docs_url=None, redoc_url=None, openapi_url=None)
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
    return SCENARIO


@app.post("/api/drill")
def drill(scenario: Scenario) -> dict:
    return {**report(scenario), "files": files(scenario)}


@app.post("/api/suggest")
def fix(scenario: Scenario) -> dict:
    return suggest(scenario)
