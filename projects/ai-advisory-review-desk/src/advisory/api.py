from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from advisory import __version__, data, engine

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="AI adoption review desk", version=__version__)


def _error(field: str, message: str) -> JSONResponse:
    return JSONResponse({"error": {"field": field, "message": message}}, status_code=422)


@app.exception_handler(engine.Bad)
def bad(_: Request, e: engine.Bad) -> JSONResponse:
    return _error(e.field, e.message)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    return _error(str(first["loc"][-1]), first["msg"])


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client: str = Field(max_length=20)
    usage_csv: str = Field("", max_length=4000)
    rate: int | None = Field(None, ge=1, le=1000)
    days: int | None = Field(None, ge=0, le=200)
    controls: dict[str, list[str]] = Field(default_factory=dict, max_length=20)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/clients")
def clients() -> dict:
    return {
        "controls": data.CONTROLS,
        "rules": engine.RULES,
        "clients": [{"id": k, "name": v["name"], "rate": v["rate"], "days": v["days"], "sample": data.sample_csv(k)} for k, v in data.CLIENTS.items()],
    }


@app.post("/api/review")
def review(a: Ask) -> dict:
    return engine.review(a.client, a.usage_csv, a.rate, a.days, a.controls)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
