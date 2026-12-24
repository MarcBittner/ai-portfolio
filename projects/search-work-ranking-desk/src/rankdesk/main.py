import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import plan, ticket
from .export import ExportError
from .models import Workspace

HERE = Path(__file__).parent
WEB = Path(os.environ.get("WEB_DIST", HERE.parents[1] / "web" / "dist"))
MAX_BODY = 3_000_000

app = FastAPI(title="Search work ranking desk")


class TicketRequest(BaseModel):
    workspace: Workspace
    id: str = Field(max_length=12)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY or "transfer-encoding" in request.headers):
        return JSONResponse({"detail": "That is more than 3 MB. Keep only the pages on the list."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def explain(_: Request, exc: RequestValidationError) -> JSONResponse:
    first = exc.errors()[0]
    where = " ".join(str(p) for p in first["loc"] if p not in ("body", "workspace"))
    message = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"detail": f"{where}: {message}" if where else message}, 422)


@app.exception_handler(ExportError)
async def bad_export(_: Request, exc: ExportError) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return {**json.loads((HERE / "sample.json").read_text("utf-8")), "export": (HERE / "sample.csv").read_text("utf-8")}


@app.post("/api/plan")
def make_plan(ws: Workspace) -> dict:
    return plan.build(ws)


@app.post("/api/ticket")
def make_ticket(body: TicketRequest) -> dict:
    out = plan.build(body.workspace)
    item = next((i for i in out["items"] if body.id in (i["id"], *i["members"])), None)
    request = next((r for r in body.workspace.requests if r.id == body.id), None)
    if not item or not request:
        raise HTTPException(404, "No such request on the list")
    if item["status"] != "do":
        raise HTTPException(409, "Only work that is in this month gets a ticket")
    return ticket.write(request.model_dump(), out["facts"][request.id], item)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
