import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .propose import NoProposal, ask

DIST = Path(os.environ.get("WEB_DIST") or Path(__file__).parents[2] / "web" / "dist")
CALLS_PER_HOUR = 120


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient() as client:
        app.state.client, app.state.calls = client, []
        yield


app = FastAPI(title="Listing stock link gate", lifespan=lifespan)


class Item(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    name: str = Field(max_length=60)
    grams: float | None = None


class Ask(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    grams: float | None = Field(default=None, gt=0, lt=1e7)
    skus: list[Item] = Field(min_length=1, max_length=40)


@app.exception_handler(RequestValidationError)
def bad_request(_: Request, e: RequestValidationError):
    return JSONResponse({"error": f"The request is not complete: check {e.errors()[0]['loc'][-1]}."}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/propose")
async def propose(body: Ask, request: Request):
    """A link from the model, or link null with the reason, so that the page can fall back to its rules."""
    calls, now = request.app.state.calls, time.monotonic()
    calls[:] = [t for t in calls if now - t < 3600]
    if len(calls) >= CALLS_PER_HOUR:
        return {"link": None, "reason": "The model has had its share of questions for this hour."}
    calls.append(now)
    try:
        link, label = await ask(body.title, body.grams, [s.model_dump() for s in body.skus], request.app.state.client)
    except NoProposal as e:
        return {"link": None, "reason": str(e)}
    return {"link": link, "source": label}


if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/")
    def page():
        return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
