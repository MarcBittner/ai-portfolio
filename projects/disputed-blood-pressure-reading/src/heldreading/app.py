"""The web app. No sign-in; each visitor has a copy of their own in memory, dropped after an hour."""

import os
import secrets
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel

from . import practice, sample, warehouse

STATIC = Path(__file__).parent / "static"
KEEP_SECONDS = 3600
MOST_VISITORS = 500
COOKIE = "visitor"

Patient = Literal["marisol-vance", "rosa-ilves", "keisha-bramwell", "hana-okabe", "noor-haddad"]

_copies: dict[str, tuple[float, dict[str, list[str]]]] = {}
_copies_lock = threading.Lock()


class Chosen(BaseModel):
    patient: Patient


class Answer(Chosen):
    answer: Literal["practice", "outside", "unknown", "undo"]


def _token(request: Request, response: Response) -> str:
    token = request.cookies.get(COOKIE, "")
    if token not in _copies:
        token = secrets.token_urlsafe(16)
        response.set_cookie(COOKIE, token, max_age=KEEP_SECONDS, httponly=True, samesite="lax")
    return token


def _read(token: str) -> dict[str, list[str]]:
    now = time.monotonic()
    with _copies_lock:
        for old in [t for t, (seen, _) in _copies.items() if now - seen > KEEP_SECONDS]:
            del _copies[old]
        answers = _copies.get(token, (now, {}))[1]
        return {p: list(c) for p, c in answers.items()}


def _keep(token: str, answers: dict[str, list[str]]) -> None:
    with _copies_lock:
        _copies.pop(token, None)
        while len(_copies) >= MOST_VISITORS:
            del _copies[next(iter(_copies))]
        _copies[token] = (time.monotonic(), answers)


@asynccontextmanager
async def _warm(_app: FastAPI):
    practice.build({})  # parses the dbt project once, so the first visitor does not wait for it
    yield


app = FastAPI(title="Disputed blood pressure reading", lifespan=_warm, docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(warehouse.ChecksFailed)
def _blocked(_request: Request, _error: warehouse.ChecksFailed):
    message = "A check on the readings failed, so no number is shown."
    return JSONResponse({"error": message}, status_code=422)


@app.exception_handler(practice.Refused)
def _refused(_request: Request, error: practice.Refused):
    return JSONResponse({"error": str(error)}, status_code=409)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/api/start")
def start():
    return {"patients": practice.patients(), "today": sample.TODAY.isoformat()}


@app.get("/api/count")
def count():
    return practice.count()


@app.post("/api/build")
def build(chosen: Chosen, request: Request, response: Response):
    token = _token(request, response)
    answers = _read(token)
    _keep(token, answers)
    return practice.view(chosen.patient, answers)


@app.post("/api/answer")
def answer(body: Answer, request: Request, response: Response):
    token = _token(request, response)
    answers = _read(token)
    answers[body.patient] = practice.change(body.patient, answers.get(body.patient, []), body.answer)
    _keep(token, answers)
    return practice.view(body.patient, answers)


@app.post("/api/reset")
def reset(request: Request, response: Response):
    _keep(_token(request, response), {})
    return {"status": "reset"}


@app.get("/api/report.csv")
def report(request: Request):
    body = practice.report_csv(_read(request.cookies.get(COOKIE, "")))
    headers = {"Content-Disposition": 'attachment; filename="blood-pressure-number.csv"'}
    return PlainTextResponse(body, media_type="text/csv", headers=headers)


def main() -> None:
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), access_log=False)


if __name__ == "__main__":
    main()
