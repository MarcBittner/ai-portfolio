from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import checks, sample

app = FastAPI(title="Azure platform control scorecard")
PAGE = Path(__file__).parent / "static" / "index.html"
MAX = 300_000


class SampleRequest(BaseModel):
    fixed: list[str] = Field(default_factory=list, max_length=200)


class OwnRequest(BaseModel):
    resources: str = Field(max_length=MAX)
    roles: str = Field(default="", max_length=MAX)
    state: str = Field(default="", max_length=MAX)
    tags: str = Field(default=", ".join(sample.REQUIRED_TAGS), max_length=500)


def own_cards(req: OwnRequest) -> list:
    required = tuple(t.strip() for t in req.tags.split(",") if t.strip())
    try:
        if not required:
            raise checks.BadInput("Required tags: name at least one")
        resources = checks.parse_list(req.resources, "Resources", "id")
        roles = checks.parse_list(req.roles, "Role assignments", "principalName") if req.roles.strip() else None
        return checks.inventory_cards(resources, roles, req.state if req.state.strip() else None, required)
    except checks.BadInput as e:
        raise HTTPException(422, str(e)) from None


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.post("/api/sample")
def score_sample(req: SampleRequest) -> dict:
    fixed = set(req.fixed)
    return {"cards": checks.sample_cards(fixed), "savings": checks.savings(fixed)}


@app.post("/api/own")
def score_own(req: OwnRequest) -> dict:
    return {"cards": own_cards(req), "savings": []}


@app.get("/api/example")
def example() -> dict:
    public = [{k: v for k, v in r.items() if k != "_coded"} for r in sample.resources()]
    return {"resources": public, "roles": sample.roles(), "state": "\n".join(sample.state_ids())}


@app.post("/api/evidence/sample", response_class=PlainTextResponse)
def evidence_sample(req: SampleRequest) -> str:
    return checks.evidence(checks.sample_cards(set(req.fixed)), "invented sample data", date.today().isoformat())


@app.post("/api/evidence/own", response_class=PlainTextResponse)
def evidence_own(req: OwnRequest) -> str:
    return checks.evidence(own_cards(req), "az CLI output pasted by the user", date.today().isoformat())
