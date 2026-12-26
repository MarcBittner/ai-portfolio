import os
import time
from collections import deque
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import reader

MAX_TEXT = 12_000
MAX_BODY = 100_000
CALLS_PER_MINUTE = 12
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

app = FastAPI(title="Underwriting handoff rule desk")
calls: deque[float] = deque()


class Pasted(BaseModel):
    text: str


@app.exception_handler(RequestValidationError)
def malformed(_: Request, __: RequestValidationError) -> JSONResponse:
    return JSONResponse({"detail": "Send the text of a submission."}, 422)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY or "transfer-encoding" in request.headers):
        return JSONResponse({"detail": "That is too long. Paste at most 12,000 characters."}, 413)
    return await call_next(request)


def busy() -> bool:
    now = time.monotonic()
    while calls and now - calls[0] > 60:
        calls.popleft()
    if len(calls) >= CALLS_PER_MINUTE:
        return True
    calls.append(now)
    return False


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/read")
def read(pasted: Pasted) -> dict:
    if not pasted.text.strip():
        raise HTTPException(422, "Paste the text of a submission first.")
    if len(pasted.text) > MAX_TEXT:
        raise HTTPException(422, "That is too long. Paste at most 12,000 characters.")
    # Half of a character pair is valid JSON but cannot be sent back, so it becomes a question mark.
    text = pasted.text.encode("utf-8", "replace").decode()
    out = reader.read(text, date.today().year, busy=busy())
    if not out["readings"]:
        raise HTTPException(422, "None of the six facts was found in this text. Name the business, a value, a roof age, "
                                 "sprinklers, losses or the distance to the coast.")
    return out


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
