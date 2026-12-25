import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent
from .check import Day, Limits, at_checkout, check
from .request import parse
from .samples import SAMPLES

MOST_BYTES = 200_000
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
app = FastAPI(title="Shopping agent listing check")
Text = Annotated[str, Field(min_length=1, max_length=4000)]


class RequestText(BaseModel):
    text: str = Field(max_length=1000)
    today: Day


class Run(BaseModel):
    limits: Limits
    offers: list[agent.Offer] = Field(min_length=1, max_length=8)
    opening: bool = False


class One(BaseModel):
    limits: Limits
    text: Text


class Checkout(BaseModel):
    limits: Limits
    approved: Text
    live: Text


@app.middleware("http")
async def guard(request: Request, go):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and ("transfer-encoding" in request.headers or not size.isdigit() or int(size) > MOST_BYTES):
        return JSONResponse({"detail": "That is too long."}, 413, {"cache-control": "private, no-store"})
    response = await go(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.exception_handler(RequestValidationError)
async def plain_errors(_: Request, error: RequestValidationError):
    first = error.errors()[0]
    where = next((str(x) for x in reversed(first["loc"]) if isinstance(x, str)), "request")
    return JSONResponse({"detail": f"{where}: {first['msg']}."}, 422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return {**SAMPLES, "model": agent.connected() is not None}


@app.post("/api/request")
def request_text(r: RequestText) -> dict:
    found = parse(r.text, r.today)
    if not any(found.values()):
        raise HTTPException(422, "No condition found in the request. Write a height, a price or a date, or set the fields below.")
    return found


@app.post("/api/run")
async def run(r: Run) -> dict:
    if len({o.id for o in r.offers}) < len(r.offers):
        raise HTTPException(422, "Offers need different ids.")
    if r.opening:  # the first screen is there at once and the same for everybody
        return await agent.run(r.limits, r.offers, None, "This is the opening example.")
    return await agent.run(r.limits, r.offers, agent.connected())


@app.post("/api/check")
def one(r: One) -> dict:
    return check(r.text, r.limits)


@app.post("/api/checkout")
def checkout(r: Checkout) -> dict:
    return at_checkout(r.approved, r.live, r.limits)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
