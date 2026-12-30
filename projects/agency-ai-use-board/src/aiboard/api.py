"""Stateless: the visitor's browser holds the inventory and decisions, so nothing is shared or stored."""

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator

from . import data, rules

STATIC = Path(__file__).parent / "static"
MAX_BODY = 60_000

app = FastAPI(title="agency-ai-use-board", docs_url=None, redoc_url=None, openapi_url=None)


class Use(BaseModel):
    id: str = Field(min_length=1, max_length=12)
    name: str = Field(min_length=1, max_length=80)
    office: Literal[tuple(data.OFFICES)]
    stage: Literal[tuple(data.STAGES)]
    capability: Literal[tuple(data.CAPABILITIES)]
    platform: Literal[tuple(data.PLATFORMS)]
    data: Literal["public", "internal", "personal", "health"]
    affects_people: bool
    human_review: bool
    risk_assessed: bool
    privacy_assessed: bool
    monitored: bool
    owner: bool
    sso: bool
    central_logs: bool
    standard_api: bool

    @field_validator("name")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("enter a name")
        return v.strip()


class Inventory(BaseModel):
    uses: list[Use] = Field(max_length=60)
    decisions: dict[str, Literal["approve", "conditions", "return"]] = Field(default_factory=dict)


class Decide(BaseModel):
    use: Use
    decision: Literal["approve", "conditions", "return"]
    reviewer: str = Field(default="", max_length=60)


def _error(status: int, field: str, message: str) -> JSONResponse:
    return JSONResponse({"error": message, "field": field}, status_code=status)


@app.exception_handler(RequestValidationError)
async def _invalid(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    field = str(first["loc"][-1])
    return _error(422, field, f"{field}: {first['msg']}")


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    length = request.headers.get("content-length")
    if request.method == "POST" and (length is None or not length.isdigit() or int(length) > MAX_BODY):
        return _error(413, "body", "request too large")
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/start")
def start():
    return {
        "uses": data.seed(),
        "offices": data.OFFICES,
        "stages": data.STAGES,
        "platforms": data.PLATFORMS,
        "approved_platforms": data.APPROVED_PLATFORMS,
        "capabilities": data.CAPABILITIES,
        "data": data.DATA,
        "decisions": rules.DECISIONS,
    }


@app.post("/api/assess")
def assess(body: Inventory):
    uses = [u.model_dump() for u in body.uses]
    return {**rules.landscape(uses), "brief": rules.brief(uses, body.decisions)}


@app.post("/api/decide")
def decide(body: Decide):
    if not body.reviewer.strip():
        return _error(422, "reviewer", "reviewer: enter your name")
    found = rules.findings(body.use.model_dump())
    blockers = [f["title"] for f in found if f["severity"] == "block"]
    if body.decision == "approve" and found:
        return _error(409, "decision", f"cannot approve as is: {len(found)} open finding(s)")
    if body.decision == "conditions" and blockers:
        return _error(409, "decision", "conditions cannot cover a blocker: " + "; ".join(blockers))
    if body.decision == "conditions" and not found:
        return _error(409, "decision", "there is nothing to set as a condition")
    return {
        "id": body.use.id,
        "decision": body.decision,
        "label": rules.DECISIONS[body.decision],
        "reviewer": body.reviewer.strip(),
        "conditions": [f["condition"] for f in found],
    }
