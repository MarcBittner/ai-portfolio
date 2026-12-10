from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, evaluate, llm, match
from .data import AS_OF, FIRMS, GUIDED
from .service import Rejected, Service

STATIC = Path(__file__).parent / "static"
State = Literal["CA", "TX", "NY", "AZ", "NJ"]


class Intake(BaseModel):
    story: str = Field(min_length=10, max_length=2000)
    state: State = "CA"
    simulate_bad_model: bool = False


class Decision(BaseModel):
    action: Literal["send", "called"]
    firm: str | None = Field(default=None, max_length=8)
    reason: str = Field(default="", max_length=300)


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def create_app(svc: Service | None = None) -> FastAPI:
    svc = svc or Service()
    app = FastAPI(title="benefits-intake-attorney-match", version=__version__)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__, "gateway": bool(llm.gateway_url())}

    @app.get("/api/guided")
    def guided() -> dict:
        return {"cases": [{"key": k, **v} for k, v in GUIDED.items()], "firms": FIRMS, "as_of": AS_OF}

    @app.post("/api/intakes")
    def intake(body: Intake, request: Request) -> dict:
        return svc.create(body.story, body.state, body.simulate_bad_model, visitor(request))

    @app.post("/api/intakes/{case_id}/decision")
    def decision(case_id: int, body: Decision) -> dict:
        try:
            return svc.decide(case_id, body.action, body.firm, body.reason)
        except Rejected as e:
            raise HTTPException(404 if str(e) == "no such case" else 409, str(e)) from None

    @app.get("/api/dashboard")
    def dashboard() -> dict:
        return svc.dashboard()

    @app.get("/api/intakes/{case_id}")
    def get_intake(case_id: int) -> dict:
        if case_id not in svc.cases:
            raise HTTPException(404, "no such case")
        return svc.cases[case_id]

    @app.get("/api/matcher/{version}")
    def matcher(version: Literal["v1", "v2", "v3"]) -> dict:
        return match.gate(version)

    @app.post("/api/matcher/{version}/ship")
    def ship(version: Literal["v1", "v2", "v3"]) -> dict:
        try:
            return svc.ship(version)
        except Rejected as e:
            raise HTTPException(409, str(e)) from None

    @app.get("/api/audit")
    def audit() -> list[dict]:
        return svc.log[::-1]

    @app.get("/api/eval")
    def evaluation() -> dict:
        return evaluate.run()

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    return app


app = create_app()
