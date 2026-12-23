import os
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from google.protobuf.json_format import MessageToJson
from pydantic import BaseModel, Field, field_validator

from .adapters import SOURCES
from .partner import PartnerLink
from .report import field_report
from .store import LINKS, Refused, Store

STATIC = Path(__file__).parent / "static"


class Report(BaseModel):
    source: str = Field(max_length=20)
    report: dict[str, str | int | float | bool] = Field(max_length=12)

    @field_validator("report")
    @classmethod
    def short(cls, value: dict) -> dict:
        if any(len(str(k)) > 40 or len(str(v)) > 200 for k, v in value.items()):
            raise ValueError("field names are limited to 40 characters and values to 200")
        return value


class Link(BaseModel):
    link: str


class Mapping(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    lat: str = Field(min_length=1, max_length=40)
    lon: str = Field(min_length=1, max_length=40)
    scale: float = Field(gt=0, le=1e9)


class Note(BaseModel):
    who: str = Field(min_length=1, max_length=60)
    text: str = Field(min_length=1, max_length=400)


def session_id(x_session: str = Header("shared", pattern=r"^[A-Za-z0-9-]{1,40}$")) -> str:
    return x_session


def create_app(db_path: str | None = None) -> FastAPI:
    app = FastAPI(title="field-track-relay", version="1.0")
    partner = PartnerLink()
    store = Store(db_path or os.environ.get("RELAY_DB", "/tmp/relay.db"), partner)
    app.state.store = store

    @app.exception_handler(Refused)
    def refused(_: Request, error: Refused) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=409)

    def view(session: str, message: str = "") -> dict:
        state = store.load(session)
        sources = {k: {"name": v["name"], "mapping": state["mappings"][k], "fields": sorted(
            {f for m in state["messages"] if m["source"] == k for f in m["raw"]} | {
                str(state["mappings"][k][n]) for n in ("id", "lat", "lon")})} for k, v in SOURCES.items()}
        return {"message": message, "link": state["link"], "minute": state["minute"], "sources": sources,
                "messages": state["messages"], "notes": state["notes"]}

    @app.get("/health")
    def health() -> dict:
        return {"ok": True}

    @app.get("/api/state")
    def state(session: str = Depends(session_id)) -> dict:
        return view(session)

    @app.post("/api/reset")
    def reset(session: str = Depends(session_id)) -> dict:
        store.reset(session)
        return view(session, "Exercise reset.")

    @app.post("/api/v1/reports")
    def ingest(body: Report, session: str = Depends(session_id)) -> dict:
        return store.ingest(session, body.source, body.report)

    @app.post("/api/receive")
    def receive(session: str = Depends(session_id)) -> dict:
        return view(session, store.receive_batch(session))

    @app.post("/api/link")
    def link(body: Link, session: str = Depends(session_id)) -> dict:
        if body.link not in LINKS:
            raise HTTPException(422, "link must be down, thin or up")
        store.set_link(session, body.link)
        return view(session, f"Link set to {body.link}.")

    @app.post("/api/adapters/{source}")
    def adapter(source: str, body: Mapping, session: str = Depends(session_id)) -> dict:
        return view(session, store.remap(session, source, body.model_dump()))

    @app.post("/api/send")
    def send(session: str = Depends(session_id)) -> dict:
        return view(session, store.send(session))

    @app.get("/api/messages/{seq}")
    def message(seq: int, session: str = Depends(session_id)) -> dict:
        found = next((m for m in store.load(session)["messages"] if m["seq"] == seq), None)
        if found is None:
            raise HTTPException(404, "no such report")
        grpc_json = MessageToJson(partner.message(found["track"])) if "track" in found else ""
        return {"raw": found["raw"], "cot": found.get("cot", ""), "grpc": grpc_json, "reason": found["reason"]}

    @app.post("/api/notes")
    def note(body: Note, session: str = Depends(session_id)) -> dict:
        store.add_note(session, body.who, body.text)
        return view(session, "Note added.")

    @app.get("/api/report", response_class=PlainTextResponse)
    def report(session: str = "shared") -> PlainTextResponse:
        return PlainTextResponse(field_report(store.load(session)), media_type="text/markdown",
                                 headers={"Content-Disposition": 'attachment; filename="field-report.md"'})

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()
