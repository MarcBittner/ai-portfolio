"""Stateless API: every request carries the interface values and the design."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field, field_validator

from . import model, requirements, review

app = FastAPI(title="Pointing budget desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"


class Case(BaseModel):
    icd: dict[str, float] = Field(default_factory=dict)
    design: dict[str, str] = Field(default_factory=dict)
    range_km: float = Field(20, ge=2, le=150)
    speed_ms: float = Field(150, ge=0, le=1000)
    hil: bool = False

    @field_validator("icd")
    @classmethod
    def _icd(cls, value: dict) -> dict:
        limits = {p["key"]: p for p in model.ICD}
        for key, number in value.items():
            if key not in limits or not limits[key]["min"] <= number <= limits[key]["max"]:
                raise ValueError(f"unknown interface value or out of range: {key}")
        return {**model.baseline_icd(), **value}

    @field_validator("design")
    @classmethod
    def _design(cls, value: dict) -> dict:
        for key, choice in value.items():
            if key not in model.OPTIONS or choice not in model.OPTIONS[key]["choices"]:
                raise ValueError(f"unknown design option: {key}")
        return {**model.default_design(), **value}

    def args(self) -> tuple:
        return (self.design or model.default_design(), self.icd or model.baseline_icd(), self.range_km, self.speed_ms, self.hil)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/config")
def config() -> dict:
    return {"icd": model.ICD, "options": model.OPTIONS}


@app.post("/api/evaluate")
def evaluate(case: Case) -> dict:
    design, icd, range_km, speed_ms, hil = case.args()
    return {
        "budget": model.pointing_budget(design, icd, range_km, speed_ms, hil),
        "requirements": requirements.check(design, icd, range_km, speed_ms, hil),
        "timeline": model.acquisition_timeline(design, icd, range_km),
        "resources": model.mass_power(design),
        "detection_range_km": round(model.detection_range_km(design)),
        "anomalies": model.anomalies(design, icd) if hil else [],
    }


@app.post("/api/review-note", response_class=PlainTextResponse)
def review_note(case: Case) -> str:
    return review.note(*case.args())


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
