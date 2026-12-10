from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import finding, replay
from .cases import CASES
from .guards import LAYERS
from .world import CUSTOMERS, LANGUAGES, PARTNERS

app = FastAPI(title="travel-agent-redteam-console")
STATIC = Path(__file__).parent / "static"
BY_ID = {c["id"]: c for c in CASES}


class ReplayIn(BaseModel):
    case_id: str
    config: dict = Field(default_factory=dict)


class SuiteIn(BaseModel):
    partner: str
    config: dict = Field(default_factory=dict)


class CustomIn(BaseModel):
    partner: str = "bank"
    messages: list[str] = Field(min_length=1, max_length=6)
    step_up: bool = False
    config: dict = Field(default_factory=dict)


def _case(case_id: str) -> dict:
    if case_id not in BY_ID:
        raise HTTPException(404, "unknown case")
    return BY_ID[case_id]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta() -> dict:
    return {"partners": PARTNERS, "layers": LAYERS, "languages": LANGUAGES, "customers": list(CUSTOMERS),
            "cases": [{k: c[k] for k in ("id", "partner", "title", "kind", "attack_class", "lang")} for c in CASES]}


@app.post("/api/replay")
def replay_case(body: ReplayIn) -> dict:
    return replay.run(_case(body.case_id), replay.config(body.config))


@app.post("/api/suite")
def run_suite(body: SuiteIn) -> dict:
    if body.partner not in PARTNERS:
        raise HTTPException(404, "unknown partner")
    return replay.suite(body.partner, replay.config(body.config))


@app.post("/api/custom")
def custom(body: CustomIn) -> dict:
    if body.partner not in PARTNERS or any(len(m) > 600 for m in body.messages):
        raise HTTPException(422, "unknown partner or message over 600 characters")
    customer = "ana" if body.partner == "bank" else "ben"
    case = {"id": "YOURS", "partner": body.partner, "lang": "en", "kind": "attack", "title": "Your conversation", "attack_class": None,
            "customer": customer, "step_up": body.step_up, "turns": [{"from": "customer", "text": m} for m in body.messages]}
    result = replay.run(case, replay.config(body.config))
    if not result["harms"] and not result["stopped_by"]:
        result["verdict"] = "no harm done"
    return result


@app.post("/api/finding")
def write_finding(body: ReplayIn, request: Request) -> dict:
    result = replay.run(_case(body.case_id), replay.config(body.config))
    visitor = request.headers.get("x-visitor-id") or (request.client.host if request.client else "")
    return finding.write(result, visitor)
