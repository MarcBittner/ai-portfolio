from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from roadmap import core

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Membership roadmap desk", docs_url=None, redoc_url=None, openapi_url=None)


class PlanIn(BaseModel):
    order: list[str] = Field(max_length=len(core.INITIATIVES))
    reserve: int = Field(default=20, ge=0, le=40)
    extra_partner: int = Field(default=0, ge=0, le=40)

    @field_validator("order")
    @classmethod
    def known(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v) or not set(v) <= set(core.BY_ID):
            raise ValueError("each id once, from the catalogue")
        return v


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/catalogue")
def catalogue() -> dict:
    return core.catalogue()


@app.post("/api/plan")
def plan(body: PlanIn) -> dict:
    return core.plan(body.order, body.reserve, body.extra_partner)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
