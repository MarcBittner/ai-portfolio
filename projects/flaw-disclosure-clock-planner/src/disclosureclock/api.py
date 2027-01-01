from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import rules

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="Flaw disclosure clock planner", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class PlanRequest(BaseModel):
    report: Literal["only-us", "shared", "public"]
    change: Literal["none", "slip", "early", "used"] = "none"


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/api/start")
def start():
    return {
        "reports": [{"value": key, **value} for key, value in rules.REPORTS.items()],
        "changes": [
            {"value": key, "label": label, "blocked": {r: rules.blocked(r, key) for r in rules.REPORTS}}
            for key, label in rules.CHANGES.items()
        ],
        "house_rules": rules.HOUSE_RULES,
    }


@app.post("/api/plan")
def plan(request: PlanRequest):
    if reason := rules.blocked(request.report, request.change):
        raise HTTPException(409, reason)
    return rules.build(request.report, request.change)
