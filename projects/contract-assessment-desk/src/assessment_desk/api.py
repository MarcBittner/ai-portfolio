import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from .desk import Desk

app = FastAPI(title="Contract assessment desk")
desk = Desk()
STATIC = Path(__file__).parent / "static"
MAX_UPLOAD = 512_000


class Finding(BaseModel):
    key: str


def customer(cid: str) -> str:
    if cid not in desk.state:
        raise HTTPException(404, "Unknown customer.")
    return cid


def finding(cid: str, key: str) -> None:
    if key not in desk.state[customer(cid)]["findings"]:
        raise HTTPException(404, "Unknown finding.")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/customers")
def customers() -> list[dict]:
    with desk.lock:
        return [desk.summary(c) for c in desk.state]


@app.get("/api/customers/{cid}")
def detail(cid: str) -> dict:
    with desk.lock:
        return desk.detail(customer(cid))


@app.post("/api/customers/{cid}/assess")
def assess(cid: str) -> dict:
    with desk.lock:
        desk.assess(customer(cid))
        return desk.detail(cid)


@app.get("/api/customers/{cid}/scanner-report")
def scanner_report(cid: str) -> Any:
    with desk.lock:
        return desk.state[customer(cid)]["report"]


@app.put("/api/customers/{cid}/scanner-report")
async def upload(cid: str, request: Request) -> dict:
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_UPLOAD:
            raise HTTPException(413, "Report is larger than 500 KB.")
    try:
        report = json.loads(bytes(body))
        with desk.lock:
            desk.upload(customer(cid), report)
    except (ValueError, KeyError, RecursionError) as e:
        raise HTTPException(422, str(e)) from e
    return {"status": "stored"}


@app.post("/api/customers/{cid}/apply-fix")
def apply_fix(cid: str, body: Finding) -> dict:
    with desk.lock:
        finding(cid, body.key)
        try:
            desk.apply_fix(cid, body.key)
        except ValueError as e:
            raise HTTPException(409, str(e)) from e
        return desk.detail(cid)


@app.post("/api/customers/{cid}/ticket")
def ticket(cid: str, body: Finding) -> dict:
    with desk.lock:
        finding(cid, body.key)
        return desk.ticket(cid, body.key)


@app.get("/api/customers/{cid}/report", response_class=PlainTextResponse)
def report(cid: str) -> str:
    with desk.lock:
        try:
            return desk.report(customer(cid))
        except ValueError as e:
            raise HTTPException(409, str(e)) from e


@app.post("/api/reset")
def reset() -> dict:
    with desk.lock:
        desk.reset()
    return {"status": "reset"}
