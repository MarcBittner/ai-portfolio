import os
import time
from collections import deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as AnyHTTPException

from . import reader

CALLS_PER_MINUTE = 12
app = FastAPI(title="AI corpus license desk", docs_url=None, redoc_url=None)
recent_calls: deque[float] = deque()


class Block(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    collection: str = Field(min_length=1, max_length=120)
    years: str = Field(max_length=40)


class Letter(BaseModel):
    text: str = Field(max_length=20_000)
    blocks: list[Block] = Field(min_length=1, max_length=200)


@app.exception_handler(RequestValidationError)
async def refuse(_: Request, exc: RequestValidationError) -> JSONResponse:
    where = exc.errors()[0]["loc"][-1]
    words = "The letter is too long or missing. Paste up to 20,000 characters." if where == "text" else \
        "Send a letter and between 1 and 200 blocks of articles."
    return JSONResponse({"detail": words}, status_code=422)


@app.exception_handler(AnyHTTPException)
async def lead_back(request: Request, exc: AnyHTTPException) -> Response:
    """A person who opens an address that does not exist lands on the desk. A program gets the 404."""
    asks_for_a_page = request.method == "GET" and "text/html" in request.headers.get("accept", "")
    if exc.status_code == 404 and asks_for_a_page and not request.url.path.startswith("/api/"):
        return RedirectResponse("/")
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)


def model_is_busy() -> bool:
    now = time.monotonic()
    while recent_calls and now - recent_calls[0] > 60:
        recent_calls.popleft()
    if len(recent_calls) >= CALLS_PER_MINUTE:
        return True
    recent_calls.append(now)
    return False


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/read-offer")
def read_offer(letter: Letter) -> dict:
    if not letter.text.strip():
        raise HTTPException(422, "Paste the letter first.")
    busy = bool(os.environ.get("LLM_GATEWAY_URL")) and model_is_busy()
    return reader.read(letter.text, [b.model_dump() for b in letter.blocks], busy=busy)


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
def no_such_address(path: str) -> None:
    raise HTTPException(404, "There is no such address.")


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
