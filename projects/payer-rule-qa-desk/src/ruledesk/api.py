from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine
from .data import CASES, FIELDS, PAYERS, TODAY

STATIC = Path(__file__).parent / "static"
CaseId = Literal["A", "B", "C", "D", "E", "F"]

app = FastAPI(title="Payer rule QA desk", docs_url=None, redoc_url=None, openapi_url=None)


class Audit(BaseModel):
    case: CaseId
    marks: dict[str, Literal["ok", "wrong"]] = Field(default_factory=dict, max_length=7)


class Change(BaseModel):
    payer: Literal["north", "cedar", "harbor"]
    pa_required: bool
    min_weeks: int = Field(ge=0, le=26)
    max_note_age: int = Field(ge=1, le=365)
    neuro_required: bool
    channel: Literal["portal", "fax", "phone"]
    source: str = Field("", max_length=200)


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    return {"today": TODAY.isoformat(), "fields": FIELDS,
            "cases": [engine.public_case(c) for c in CASES],
            "payers": {k: v | {"guide": engine.guide(v)} for k, v in PAYERS.items()},
            "metrics": engine.metrics()}


@app.post("/api/audit")
def audit(body: Audit):
    return engine.score(body.case, dict(body.marks))


@app.get("/api/tree/{case}")
def tree(case: CaseId):
    record = CASES[case]
    return engine.decide(engine.truth_values(record), PAYERS[record["payer"]])


@app.post("/api/change")
def change(body: Change):
    updates = body.model_dump(exclude={"payer", "source"})
    return engine.change(body.payer, updates, body.source.strip())
