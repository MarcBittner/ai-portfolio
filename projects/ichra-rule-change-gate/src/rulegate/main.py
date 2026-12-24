import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from .repair import MAX_CODE, Budget, repair

# The page runs code that a visitor or a model wrote. It may calculate, and it may call only this server.
CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "connect-src 'self'; worker-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'self'"
)

app = FastAPI(title="ICHRA rule change gate", docs_url=None, redoc_url=None)
budget = Budget()


class Ask(BaseModel):
    code: str = Field(min_length=1, max_length=MAX_CODE)
    intent: str = Field(max_length=400)
    problems: list[Annotated[str, StringConstraints(max_length=400)]] = Field(max_length=8)


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["content-security-policy"] = CSP
    response.headers["x-content-type-options"] = "nosniff"
    if not request.url.path.startswith("/assets/"):
        response.headers["cache-control"] = "no-cache"
    return response


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/repair")
def ask_repair(ask: Ask) -> dict[str, str]:
    return repair(ask.code, ask.intent, ask.problems, budget)


@app.exception_handler(404)
async def not_found(request: Request, _):
    if request.method == "GET" and not request.url.path.startswith("/api/"):
        return RedirectResponse("/")
    return JSONResponse({"detail": "Not Found"}, status_code=404)


_dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="web")
