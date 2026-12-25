from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import desk, night
from .copybook import CopybookError

MAX_BODY = 80_000
app = FastAPI(title="COBOL abend restart desk")


class NightBody(BaseModel):
    payments: str = Field(default=night.SAMPLE, max_length=12_000)
    every: int = Field(default=5, ge=1, le=200)

    def night(self) -> night.Night:
        return night.read(self.payments)


class RestartBody(NightBody):
    program: Literal["released", "changed"]
    start: Literal["top", "checkpoint"]
    accounts: Literal["as_left", "backed_out", "restored"]


class DecodeBody(BaseModel):
    copybook: str = Field(max_length=20_000)
    hex: str = Field(max_length=40_000)
    ebcdic: bool = False
    record: int = Field(default=1, ge=1, le=100_000)
    layout: str = Field(default="", max_length=60)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > MAX_BODY:
            return JSONResponse({"message": "That is more than this page takes."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith(("/api", "/health")) else "no-cache"
    response.headers["X-Content-Type-Options"] = "nosniff"
    if not request.url.path.startswith("/docs"):
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'"
    return response


def _say(status: int):
    return lambda _request, error: JSONResponse({"message": str(error)}, status)


app.add_exception_handler(night.InputError, _say(422))
app.add_exception_handler(CopybookError, _say(422))
app.add_exception_handler(ValueError, _say(422))
app.add_exception_handler(desk.Refused, _say(409))
app.add_exception_handler(TimeoutError, lambda *_: JSONResponse({"message": "Too many jobs are running. Press the button again in a moment."}, 429))
app.add_exception_handler(Exception, lambda *_: JSONResponse({"message": "The job could not be run. Nothing was kept; try again."}, 500))


@app.exception_handler(RequestValidationError)
def invalid(_request, error: RequestValidationError):
    field = str(error.errors()[0]["loc"][-1]) if error.errors() else ""
    known = {"every": "The checkpoint interval must be a whole number from 1 to 200.", "payments": "The payment list is too long.",
             "copybook": "The copybook is too long.", "hex": "Paste at most 20,000 bytes.", "record": "The record number must be 1 or more."}
    return JSONResponse({"message": known.get(field, "The request could not be read.")}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    copybook = (desk.COBOL / "copybooks" / "PAYREC.cpy").read_text()
    accounts = [{"account": f"{no:06}", "name": name, "balance": desk.dollars(cents)} for no, name, cents in night.ACCOUNTS]
    return {"payments": night.SAMPLE, "every": 5, "copybook": copybook, "accounts": accounts, "difference": desk.difference()}


@app.post("/api/tonight")
def tonight(body: NightBody):
    return desk.tonight(body.night(), body.every)


@app.post("/api/restart")
def restart(body: RestartBody):
    return desk.restart(body.night(), body.every, body.program, body.start, body.accounts)


@app.post("/api/compare")
def compare(body: NightBody):
    return desk.compare(body.night(), body.every)


@app.post("/api/change-record")
def change_record(body: RestartBody):
    return PlainTextResponse(desk.change_record(body.night(), body.every, body.program, body.start, body.accounts))


@app.post("/api/decode")
def decode(body: DecodeBody):
    return desk.decode(body.copybook, body.hex, body.ebcdic, body.record, body.layout)


app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True))
