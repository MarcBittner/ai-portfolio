from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from idrd import core

app = FastAPI(title="Identity drift and access review desk")
STATIC = Path(__file__).parent / "static"


class Choices(BaseModel):
    choices: dict[str, str] = Field(max_length=50)


class Done(BaseModel):
    done: list[str] = Field(default_factory=list, max_length=100)


class Decision(BaseModel):
    reviewer: str = Field(max_length=60)
    decision: str = Field(max_length=10)
    note: str = Field(default="", max_length=300)


class Decisions(BaseModel):
    decisions: dict[str, Decision] = Field(max_length=100)


def _run(call, *args):
    try:
        return call(*args)
    except ValueError as err:
        raise HTTPException(422, str(err)) from err


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True, "drift_items": len(core.drift())}


@app.get("/api/drift")
def drift():
    return {"items": core.drift(), "files": core.TF_FILES}


@app.post("/api/pull-request")
def pull_request(body: Choices):
    return _run(core.pull_request, body.choices)


@app.get("/api/events")
def events():
    return core.TENANT["events"]


@app.get("/api/events/{event_id}")
def event_plan(event_id: str):
    return _run(core.plan, event_id)


@app.post("/api/events/{event_id}/verify")
def event_verify(event_id: str, body: Done):
    return _run(core.verify, event_id, body.done)


@app.get("/api/review")
def review():
    return {"rows": core.review_rows(), "reviewers": core.TENANT["reviewers"],
            "population_sha256": core.population_hash()}


@app.post("/api/review/evidence")
def review_evidence(body: Decisions):
    return _run(core.evidence, {k: v.model_dump() for k, v in body.decisions.items()})
