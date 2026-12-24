import threading
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import db, payouts

app = FastAPI(title="timed-out-transfer-resolver")
PAGE = Path(__file__).with_name("static") / "index.html"
# Visitors share one sample, and a reset must not land in the middle of somebody's send.
lock = threading.Lock()

STATUS = {payouts.Refused: 409, payouts.NoAnswer: 424, payouts.NotFound: 404}


def refused(_: Request, e: Exception) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, status_code=STATUS[type(e)])


for error in STATUS:
    app.add_exception_handler(error, refused)


class Number(BaseModel):
    # Only made-up numbers, so nobody can leave a real one on a shared screen.
    phone: str = Field(pattern=r"^\+000 ?555 ?[0-9]{4}$")


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/api/state")
def state() -> dict:
    with lock:
        return payouts.snapshot()


@app.post("/api/transfers/{transfer_id}/send")
def send(transfer_id: int) -> dict:
    with lock:
        payouts.send(transfer_id)
        return payouts.snapshot()


@app.post("/api/transfers/{transfer_id}/number")
def number(transfer_id: int, body: Number) -> dict:
    with lock:
        digits = body.phone.replace(" ", "")
        payouts.correct_number(transfer_id, f"{digits[:4]} {digits[4:7]} {digits[7:]}")
        return payouts.snapshot()


@app.post("/api/check")
def check() -> dict:
    with lock:
        report = payouts.check()
        return {"report": report, "state": payouts.snapshot()}


@app.post("/api/match")
def match() -> dict:
    with lock:
        report = payouts.match()
        return {"report": report, "state": payouts.snapshot()}


@app.post("/api/reset")
def reset() -> dict:
    with lock:
        db.reset()
        return payouts.snapshot()
