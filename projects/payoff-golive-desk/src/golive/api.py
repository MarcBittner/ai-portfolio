from datetime import date
from pathlib import Path

from fastapi import FastAPI, Header
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field

from . import checks, engine, guide

app = FastAPI(title="Payoff go-live desk", description="A made-up payoff API. No money moves.")
STATIC = Path(__file__).parent / "static"


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")
    allow_partial: bool = False
    statement_mode: bool = False
    allow_schedule: bool = False
    echo_reference: bool = False


class Handling(BaseModel):
    model_config = ConfigDict(extra="forbid")
    idempotency_key: bool = False
    dedupe_events: bool = False
    forward_only: bool = False
    handle_returns: bool = False


class Setup(BaseModel):
    config: Config = Field(default_factory=Config)
    handling: Handling = Field(default_factory=Handling)


class Payoff(BaseModel):
    model_config = ConfigDict(extra="forbid")
    debt_id: str = Field(max_length=40)
    amount: int | None = None
    amount_mode: str | None = Field(default=None, max_length=20)
    send_on: date | None = None
    reference: str | None = Field(default=None, max_length=40)


class PayoffCall(BaseModel):
    config: Config = Field(default_factory=Config)
    payoff: Payoff


def error(field: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"field": field, "message": message}}, status_code=422)


@app.exception_handler(RequestValidationError)
def invalid(_, exc: RequestValidationError):
    first = exc.errors()[0]
    return error(str(first["loc"][-1]), first["msg"])


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/start")
def start():
    return {"customer": engine.CUSTOMER, "options": engine.OPTIONS, "needs": engine.NEEDS,
            "handling": engine.HANDLING,
            "debts": [{"id": k, "label": v["label"], "balance": v["balance"]} for k, v in engine.DEBTS.items()]}


@app.post("/api/v1/payoffs", summary="Create a payoff (sandbox: checked and priced, nothing stored)")
def create(body: PayoffCall, idempotency_key: str | None = Header(default=None, max_length=80)):
    try:
        out = engine.price(body.config.model_dump(), body.payoff.model_dump())
    except engine.FieldError as err:
        return error(err.field, err.message)
    return {"status": "pending", "idempotency_key": idempotency_key, **out}


@app.post("/api/run")
def run(body: Setup):
    config, handling = body.config.model_dump(), body.handling.model_dump()
    return {**engine.run(config, handling), "check": checks.run(config, handling)}


@app.post("/api/guide", response_class=PlainTextResponse)
def write_guide(body: Setup):
    return guide.markdown(body.config.model_dump(), body.handling.model_dump())


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
