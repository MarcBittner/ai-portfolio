import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from .agreements import read, unexplained
from .model import USES, Agreement, Settings, Workbook, problems
from .note import note
from .planner import plan
from .sample import sample
from .sheets import from_sheets, plain, to_sheets

app = FastAPI(title="AI use case groundwork desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 600_000


class Reading(BaseModel):
    text: str = Field(min_length=20, max_length=20_000)


class Sheets(BaseModel):
    team: str = Field(max_length=5_000)
    groundwork: str = Field(max_length=20_000)
    requests: str = Field(max_length=20_000)
    agreements: list[Agreement] = Field(default=[], max_length=20)
    settings: Settings = Settings()


@app.middleware("http")
async def small_bodies_only(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            return JSONResponse({"errors": ["That is too much text for one plan."]}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, e: RequestValidationError) -> JSONResponse:
    return JSONResponse({"errors": plain(e)}, 422)


@app.exception_handler(HTTPException)
def refused(_: Request, e: HTTPException) -> JSONResponse:
    return JSONResponse({"errors": e.detail if isinstance(e.detail, list) else [e.detail]}, e.status_code)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return {"workbook": sample(), "uses": USES}


@app.post("/api/plan")
def make_plan(wb: Workbook) -> dict:
    if found := problems(wb) + [x for a in wb.agreements for x in unexplained(a)]:
        raise HTTPException(422, found)
    p = plan(wb)
    return p | {"note": note(wb, p)}


@app.post("/api/agreements/read")
def read_agreement(body: Reading, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0] or (request.client.host if request.client else "")
    return read(body.text, visitor)


@app.post("/api/tables/import")
def import_tables(body: Sheets) -> dict:
    try:
        wb, errors, notes = from_sheets(body.team, body.groundwork, body.requests, body.agreements,
                                        body.settings.model_dump())
    except ValidationError as e:
        raise HTTPException(422, plain(e)) from e
    if wb is None:
        raise HTTPException(422, errors)
    return {"workbook": wb, "notes": sorted(set(notes))}


@app.post("/api/tables/export")
def export_tables(wb: Workbook) -> dict:
    return to_sheets(wb)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
