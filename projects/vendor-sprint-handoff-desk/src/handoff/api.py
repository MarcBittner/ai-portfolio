from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import fhirreview, messages, plan

app = FastAPI(title="vendor-sprint-handoff-desk")
STATIC = Path(__file__).parent / "static"


class Story(BaseModel):
    id: str
    title: str = Field(max_length=120)
    points: int = Field(ge=0, le=40)
    tags: list[str]
    owner: str = Field(pattern="^(internal|vendor)$")
    sprint: int = Field(ge=0, le=plan.MAX_SPRINT)
    deps: list[str]
    ac: bool
    priority: int


class Plan(BaseModel):
    stories: list[Story] = Field(max_length=20)


class Fhir(BaseModel):
    resource: str = Field(max_length=4000)


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[-1].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample")
def sample() -> dict:
    return {"brief": plan.BRIEF, "stories": plan.STORIES, "fhir": fhirreview.SAMPLE, "capacity": plan.CAPACITY}


@app.post("/api/check")
def check(p: Plan) -> dict:
    stories = [s.model_dump() for s in p.stories]
    issues = plan.check(stories)
    return {"issues": issues, "ok": not issues, **plan.summary(stories)}


@app.post("/api/fix")
def fix(p: Plan) -> dict:
    stories = [s.model_dump() for s in p.stories]
    fixed, log = plan.propose_fixes(stories)
    return {"stories": fixed, "changes": log, "issues": plan.check(fixed), **plan.summary(fixed)}


@app.post("/api/message")
def message(p: Plan, request: Request) -> dict:
    stories = [s.model_dump() for s in p.stories]
    issues = plan.check(stories)
    _, log = plan.propose_fixes(stories)
    return messages.draft(issues, log, visitor(request))


@app.post("/api/fhir")
def fhir(b: Fhir) -> dict:
    findings = fhirreview.review(b.resource)
    return {"findings": findings, "blocked": any(f["level"] == "error" for f in findings)}
