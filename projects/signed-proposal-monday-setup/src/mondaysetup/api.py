"""Stateless: the visitor's change travels with each request, so no visitor sees another's."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from mondaysetup.count import run_count
from mondaysetup.facts import load_proposal
from mondaysetup.setup import STAFF, set_up

WEB = Path(__file__).parent / "web"
SAMPLES = ["d1-food-bank", "d2-church-school", "d3-shelter", "d4-choir", "d5-land-trust"]

app = FastAPI(title="Signed proposal to Monday", docs_url=None, redoc_url=None, openapi_url=None)


class Swap(BaseModel):
    out: str = Field(max_length=20)
    new: str = Field(alias="in", max_length=20)


class Change(BaseModel, extra="forbid"):
    start_date: str | None = Field(default=None, max_length=10)
    monthly_fee: str | None = Field(default=None, max_length=12)
    replace: Swap | None = None


class Request(BaseModel, extra="forbid"):
    proposal: str = Field(max_length=30)
    change: Change | None = None


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/proposals")
def proposals() -> dict:
    items = []
    for proposal_id in SAMPLES:
        text = load_proposal(proposal_id)
        lines = text.splitlines()
        client = next(x.removeprefix("Client: ") for x in lines if x.startswith("Client: "))
        about = next(x.removeprefix("About the client: ") for x in lines if x.startswith("About the client: "))
        items.append({"id": proposal_id, "client": client, "about": about, "text": text})
    return {"proposals": items, "staff": STAFF}


@app.post("/api/setup")
def setup(request: Request) -> dict:
    if request.proposal not in SAMPLES:
        raise HTTPException(422, "There is no such proposal.")
    change = request.change.model_dump(by_alias=True, exclude_none=True) if request.change else None
    try:
        result = set_up(request.proposal, change)
    except ValueError as problem:
        raise HTTPException(422, str(problem)) from None
    result["count"] = run_count()
    return result


@app.get("/")
def page() -> FileResponse:
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
