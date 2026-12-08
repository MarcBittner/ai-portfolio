from datetime import date
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, llm
from .cases import AS_OF, GUIDED, REFUSE_QUESTION
from .evaluate import run as run_eval
from .service import Rejected, Service
from .store import Store

STATIC = Path(__file__).parent / "static"


class NewCase(BaseModel):
    text: str = Field(min_length=20, max_length=6000)
    as_of: str = AS_OF
    simulate_bad_model: bool = False


class Override(BaseModel):
    field: str
    value: str = Field(max_length=80)
    reason: str = Field(max_length=300)
    actor: str = Field(default="reviewer", max_length=40)


class Approve(BaseModel):
    reviewer: str = Field(default="reviewer", max_length=40)
    note: str = Field(default="", max_length=400)


class Ask(BaseModel):
    case_id: int | None = None
    question: str = Field(min_length=2, max_length=300)


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def create_app(store: Store | None = None) -> FastAPI:
    svc = Service(store or Store())
    app = FastAPI(title="debt-lawsuit-response-assistant", version=__version__)

    def need(case_id: int) -> dict:
        v = svc.view(case_id)
        if not v:
            raise HTTPException(404, "no such case")
        return v

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__, "gateway": bool(llm.gateway_url())}

    @app.get("/api/guided")
    def guided() -> dict:
        return {
            "cases": [{"key": k, **v} for k, v in GUIDED.items()],
            "refuse_question": REFUSE_QUESTION,
            "as_of": AS_OF,
        }

    @app.post("/api/cases")
    def create(body: NewCase, request: Request) -> dict:
        try:
            as_of = date.fromisoformat(body.as_of)
        except ValueError:
            raise HTTPException(422, "as_of must be YYYY-MM-DD") from None
        return need(svc.create(body.text, as_of, body.simulate_bad_model, visitor(request)))

    @app.get("/api/cases/{case_id}")
    def get_case(case_id: int) -> dict:
        return need(case_id)

    @app.post("/api/cases/{case_id}/override")
    def override(case_id: int, body: Override) -> dict:
        try:
            return svc.override(case_id, body.field, body.value, body.reason, body.actor)
        except Rejected as e:
            raise HTTPException(422 if "no such" not in str(e) else 404, str(e)) from None

    @app.post("/api/cases/{case_id}/approve")
    def approve(case_id: int, body: Approve) -> dict:
        try:
            return svc.approve(case_id, body.reviewer, body.note)
        except Rejected as e:
            raise HTTPException(409 if "escalated" in str(e) else 404, str(e)) from None

    @app.post("/api/ask")
    def ask(body: Ask) -> dict:
        return svc.ask(body.case_id, body.question)

    @app.get("/api/audit")
    def audit() -> list[dict]:
        return svc.store.audit_log()

    @app.get("/api/eval")
    def evaluation() -> dict:
        return _eval()

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    return app


@lru_cache(maxsize=1)
def _eval() -> dict:
    return run_eval()


app = create_app()
