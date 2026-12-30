from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, field_validator

from . import contract
from .store import Store, partner_record

STATIC = Path(__file__).parent / "static"
Session = Header(alias="x-session", min_length=8, max_length=64, pattern=r"^[A-Za-z0-9-]+$")


class Intake(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    chief_complaint: str = Field(min_length=3, max_length=200)
    symptom_days: StrictInt = Field(ge=0, le=3650)
    allergies: str = Field(min_length=1, max_length=120)
    pharmacy: str | None = Field(default=None, max_length=80)
    consent: StrictBool

    @field_validator("consent")
    @classmethod
    def agreed(cls, v: bool) -> bool:
        if not v:
            raise ValueError("consent is needed before anything is sent")
        return v


class Change(BaseModel):
    changes: list[str] = Field(default=[], max_length=10)
    shims: list[str] = Field(default=[], max_length=10)


def create_app() -> FastAPI:
    app = FastAPI(title="Intake widget release desk")
    store = Store()

    def found(enc: dict | None) -> dict:
        if not enc:
            raise HTTPException(404, "no such encounter")
        return {**enc, "partner_record": partner_record(enc)}

    @app.get("/health")
    async def health() -> dict:
        return {"ok": True}

    @app.get("/api/contract")
    async def current() -> dict:
        return {"version": contract.VERSION, "fields": contract.FIELDS, "changes": contract.CHANGES}

    @app.post("/api/encounters")
    async def submit(intake: Intake, x_session: str = Session, idempotency_key: str = Header(min_length=8, max_length=64)) -> dict:
        enc, created = store.add(x_session, idempotency_key, intake.model_dump(exclude_none=True))
        return {**found(enc), "created": created}

    @app.get("/api/encounters")
    async def queue(x_session: str = Session) -> list[dict]:
        return [found(e) for e in store.list(x_session)]

    @app.post("/api/encounters/{encounter_id}/deliver")
    async def deliver(encounter_id: int, x_session: str = Session) -> dict:
        return found(store.deliver(x_session, encounter_id))

    @app.post("/api/release-check")
    async def release_check(change: Change, x_session: str = Session) -> dict:
        return contract.check(change.changes, change.shims, store.list(x_session))

    @app.get("/")
    async def home() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/partner")
    async def partner() -> FileResponse:
        return FileResponse(STATIC / "partner.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()
