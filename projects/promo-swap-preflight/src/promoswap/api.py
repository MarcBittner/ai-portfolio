from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator, model_validator

from . import core

app = FastAPI(title="Promo swap preflight")
STATIC = Path(__file__).parent / "static"
Item = Literal["melts-30", "melts-duo", "tin"]


def stamp(v):
    if v is None:
        return v
    if len(v) != 16 or not 2000 <= core.when(v).year <= 2100:
        raise ValueError("use YYYY-MM-DDTHH:MM")
    return v


class Swap(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9-]{1,40}$")
    slot: Literal["banner", "buy_box", "cart"]
    label: str = Field(min_length=1, max_length=80)
    start: str
    end: str | None = None
    item: Item | None = None
    pct: int = Field(default=0, ge=0, le=90)

    _stamps = field_validator("start", "end")(stamp)

    @model_validator(mode="after")
    def order(self):
        if self.end and self.end <= self.start:
            raise ValueError(f"end: {self.label} ends before it starts")
        if self.slot != "banner" and not self.item:
            raise ValueError("item: needed for this slot")
        return self


class Plan(BaseModel):
    swaps: list[Swap] = Field(max_length=12)
    plans_added: list[Item] = Field(default_factory=list, max_length=3)


class Preview(BaseModel):
    plan: Plan
    at: str

    _at = field_validator("at")(stamp)


class Fix(BaseModel):
    plan: Plan
    finding_id: str = Field(max_length=100)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/default")
def default():
    return core.default_plan()


@app.post("/api/check")
def check(plan: Plan):
    return core.check(plan.model_dump())


@app.post("/api/preview")
def preview(body: Preview):
    return core.preview(body.plan.model_dump(), body.at)


@app.post("/api/fix")
def fix(body: Fix):
    try:
        return core.fix(body.plan.model_dump(), body.finding_id)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/release")
def release(plan: Plan):
    return core.release(plan.model_dump())


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
