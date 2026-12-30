from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from shapingdesk import match, plan

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Data solution shaping desk", docs_url=None, redoc_url=None)

Rule = Literal["email", "phone_name", "phone", "name_zip", "initial_zip"]


class Proof(BaseModel):
    rules: list[Rule] = Field(min_length=1, max_length=5)
    target: float = Field(95, ge=50, le=100)


class Brief(Proof):
    sources: list[Literal["crm", "web", "pos", "adlogs"]] = Field(min_length=1, max_length=4)
    destinations: list[Literal["platforms", "cleanroom", "crm", "dashboard"]] = Field(min_length=1, max_length=4)
    records_m: float = Field(ge=0.1, le=100000)
    freshness: Literal["monthly", "daily", "hourly", "streaming"]
    sensitivity: Literal["hashed", "clear", "health"]
    similar: int = Field(ge=0, le=100)
    engineers: int = Field(ge=1, le=50)
    deadline_weeks: int = Field(ge=1, le=104)
    credit_price: float = Field(3.0, ge=0.5, le=20)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, exc: RequestValidationError):
    fields = {str(e["loc"][1] if len(e["loc"]) > 1 else e["loc"][0]): e["msg"] for e in exc.errors()}
    return JSONResponse({"error": "Check these fields", "fields": fields}, status_code=422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/rules")
def rules():
    return {"rules": {k: v[0] for k, v in match.RULES.items()}, "default": match.DEFAULT_RULES}


@app.post("/api/proof")
def proof(body: Proof):
    return match.proof(body.rules, body.target)


@app.post("/api/plan")
def shape(body: Brief):
    found = match.proof(body.rules, body.target)
    return plan.build(body.model_dump(), found)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
