from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .plan import state

app = FastAPI(title="Firm cutover desk")
INDEX = Path(__file__).parent / "static" / "index.html"


class Choices(BaseModel):
    cutover: Annotated[date, Field(ge=date(2027, 1, 1), le=date(2028, 12, 31))] | None = None
    slips: dict[str, Annotated[int, Field(ge=0, le=60)]] = Field(default_factory=dict, max_length=20)
    fixed: set[str] = Field(default_factory=set, max_length=40)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.post("/api/state")
def get_state(c: Choices):
    return state(c.cutover, c.slips, c.fixed)
