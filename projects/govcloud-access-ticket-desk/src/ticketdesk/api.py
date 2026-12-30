from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import findings, iam, tickets

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="govcloud-access-ticket-desk")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class Ticket(BaseModel):
    kind: str
    facts: dict[str, str] = Field(default_factory=dict)


class Request(BaseModel):
    scp: str = Field(max_length=20000)
    permission_set: str = Field(max_length=20000)
    boundary: str = Field(default="", max_length=20000)
    action: str = Field(max_length=200)
    resource: str = Field(max_length=1000)
    region: str = Field(max_length=50)


class Findings(BaseModel):
    csv: str = Field(max_length=50000)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/tickets")
def queue():
    return tickets.catalog()


@app.post("/api/decide")
def decide(ticket: Ticket):
    try:
        return tickets.decide(ticket.kind, ticket.facts)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None


@app.get("/api/access/sample")
def access_sample():
    return iam.SAMPLE


@app.post("/api/access")
def access(request: Request):
    try:
        return iam.trace(**request.model_dump())
    except ValueError as error:
        raise HTTPException(422, str(error)) from None


@app.get("/api/findings/sample")
def findings_sample():
    return {"csv": findings.SAMPLE}


@app.post("/api/findings")
def findings_order(body: Findings):
    try:
        return findings.order(body.csv)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
