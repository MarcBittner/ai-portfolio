import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import domain

STATIC = Path(__file__).parent / "static"
MAX_BODY = 4096
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")

app = FastAPI(title="Request console", docs_url=None, redoc_url=None, openapi_url=None)
store = domain.Store()


def error(code: str, message: str, field: str | None, status: int) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "field": field, "message": message}}, status)


@app.exception_handler(domain.Refused)
async def refused(_: Request, e: domain.Refused) -> JSONResponse:
    return error(e.code, e.message, e.field, e.status)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, __: RequestValidationError) -> JSONResponse:
    return error("bad_request", "The request body must be a JSON object.", None, 422)


@app.middleware("http")
async def headers(request: Request, call_next):
    length = request.headers.get("content-length", "0")
    if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY
                                     or "transfer-encoding" in request.headers):
        return error("too_large", "The request is too large.", None, 413)
    response: Response = await call_next(request)
    response.headers["Content-Security-Policy"] = CSP
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def session_id(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", value):
        raise domain.Refused("no_session", "A session id is required.", "x-session", 400)
    return value


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/tenants")
def tenants() -> dict[str, Any]:
    return {"tenants": domain.TENANTS, "roles": domain.ROLES}


@app.get("/api/{tenant}/interactions")
def interactions(tenant: str, x_role: str = Header("")) -> list[dict[str, Any]]:
    domain.check_context(tenant, x_role)
    return domain.contract(x_role)


@app.get("/api/{tenant}/requests")
async def requests(tenant: str, x_role: str = Header(""),
                   x_session: str = Header("")) -> list[dict[str, Any]]:
    return domain.visible(store, session_id(x_session), tenant, x_role)


@app.post("/api/{tenant}/interactions/{interaction}")
async def interact(tenant: str, interaction: str, values: dict[str, Any],
                   x_role: str = Header(""), x_session: str = Header("")) -> dict[str, Any]:
    return domain.run(store, session_id(x_session), tenant, x_role, interaction, values)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


app.mount("/assets", StaticFiles(directory=STATIC / "assets", check_dir=False), name="assets")
