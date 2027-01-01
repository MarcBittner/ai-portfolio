"""One page and three routes. Nothing is stored: the browser keeps its own rule changes and answers."""
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .rules import DEFAULTS, LABS, SCREENING_DAY
from .study import RECORDS, evaluate

STATIC = Path(__file__).parent / "static"
IDS = {r["id"] for r in RECORDS}
CHOICES = {"diabetes": {"t2d", "t1d", "prediabetes"}, "glp1": {"never", "stopped", "takes"},
           "mi": {"none", "had"}, **{lab: {"value"} for lab in LABS}}


class Rules(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    age_min: int = Field(DEFAULTS["age_min"], ge=18, le=100)
    age_max: int = Field(DEFAULTS["age_max"], ge=18, le=100)
    hba1c_min: float = Field(DEFAULTS["hba1c_min"], ge=4, le=15)
    hba1c_max: float = Field(DEFAULTS["hba1c_max"], ge=4, le=15)
    hba1c_days: int = Field(DEFAULTS["hba1c_days"], ge=1, le=1500)
    ldl_min: float = Field(DEFAULTS["ldl_min"], ge=0, le=300)
    ldl_days: int = Field(DEFAULTS["ldl_days"], ge=1, le=1500)
    egfr_min: float = Field(DEFAULTS["egfr_min"], ge=0, le=150)
    egfr_days: int = Field(DEFAULTS["egfr_days"], ge=1, le=1500)
    bmi_min: float = Field(DEFAULTS["bmi_min"], ge=10, le=60)
    bmi_days: int = Field(DEFAULTS["bmi_days"], ge=1, le=1500)
    glp1_months: int = Field(DEFAULTS["glp1_months"], ge=1, le=120)
    mi_months: int = Field(DEFAULTS["mi_months"], ge=1, le=120)

    @model_validator(mode="after")
    def in_order(self):
        if self.age_min > self.age_max:
            raise ValueError("The lowest age is above the highest age.")
        if self.hba1c_min > self.hba1c_max:
            raise ValueError("The lowest HbA1c is above the highest HbA1c.")
        return self


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    patient: str = Field(max_length=8)
    rule: Literal["diabetes", "hba1c", "ldl", "egfr", "bmi", "glp1", "mi"]
    choice: str = Field(max_length=16)
    value: float | None = Field(None, gt=0, le=1000)
    unit: str | None = Field(None, max_length=16)
    date: str | None = Field(None, max_length=10)

    @model_validator(mode="after")
    def complete(self):
        if self.patient not in IDS:
            raise ValueError("There is no such patient.")
        if self.choice not in CHOICES[self.rule]:
            raise ValueError("That answer does not belong to this question.")
        if self.rule in LABS and (self.value is None or self.unit not in LABS[self.rule][2]):
            raise ValueError("Give a number and its unit.")
        if self.choice in ("stopped", "had"):
            if not self.date:
                raise ValueError("Give the date.")
            if date.fromisoformat(self.date) > SCREENING_DAY:
                raise ValueError("The date is after screening day.")
        else:
            self.date = None
        return self


class Check(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rules: Rules = Rules()
    answers: list[Answer] = Field(default_factory=list, max_length=200)


app = FastAPI(title="Study entry rule line finder", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/study")
def study() -> dict:
    return {"screening_day": SCREENING_DAY.isoformat(), "rules": DEFAULTS, "records": RECORDS}


@app.post("/api/check")
def check(body: Check) -> dict:
    # One answer per patient and question: the last one sent counts.
    answers = {(a.patient, a.rule): a.model_dump() for a in body.answers}
    return evaluate(body.rules.model_dump(), list(answers.values()))


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
