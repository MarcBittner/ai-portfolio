"""HTTP service. It keeps no state between requests, so visitors cannot disturb each other and a restart loses nothing."""

import os
from pathlib import Path
from threading import BoundedSemaphore
from typing import Annotated, Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict
from starlette.formparsers import MultiPartParser

from . import desk
from .diagnose import Evidence, diagnose
from .logs import LogError
from .papers import desk_note, record_text
from .pcap import CaptureError
from .settings import Settings
from .simulate import BY_ID, CALLS

MAX_CAPTURE = 8_000_000
MAX_TEXT = 1_000_000
MAX_CALLS = 50
MAX_BODY = 2 * MAX_CAPTURE + 3 * MAX_TEXT + 100_000
Kind = Literal["outside", "sbc", "firewall", "contacts", "flow"]
FILE_NAMES = {"outside": "outside.pcap", "sbc": "sbc.pcap", "firewall": "firewall.log", "contacts": "contact-record.json",
              "flow": "contact-flow.log"}

app = FastAPI(title="Dropped call proof desk", docs_url=None, redoc_url=None, openapi_url=None)
reading = BoundedSemaphore(2)  # reading two uploads at a time fits in the memory of the container
MultiPartParser.spool_max_size = MAX_BODY  # an upload must not reach the disk
MAX_UPLOADS = 4
uploads = 0


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request does not say how long it is."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "These files are too large. A capture may have 8 MB."}, 413)
    if int(request.headers.get("content-length", 0)) > MAX_TEXT:
        global uploads
        if uploads >= MAX_UPLOADS:
            async for _ in request.stream():  # a browser reads the answer only after it has sent everything
                pass
            return JSONResponse({"detail": "Other visitors are loading captures. Try again in a few seconds."}, 429)
        uploads += 1
        try:
            response = await call_next(request)
        finally:
            uploads -= 1
    else:
        response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.exception_handler(RequestValidationError)
async def unreadable(_: Request, error: RequestValidationError) -> JSONResponse:
    first = error.errors()[0]
    names = {"fw_sip_sources": "Carrier addresses that may reach SIP", "sbc_rtp_low": "SBC audio ports, from",
             "sbc_rtp_high": "SBC audio ports, to", "fw_rtp_low": "Firewall audio ports, from",
             "fw_rtp_high": "Firewall audio ports, to", "udp_flood_pps": "UDP flood limit",
             "peak_calls": "Calls at once at the busiest hour"}
    field = names.get(str(first["loc"][-1]), "")
    message = str(first["msg"]).removeprefix("Value error, ").replace("Input should be", "must be")
    return JSONResponse({"detail": f"{field}: {message}" if field and not message[0].isupper() else message}, 422)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/api/replay")
def replay(settings: Settings) -> dict:
    return desk.review(settings)


class Look(BaseModel):
    model_config = ConfigDict(extra="forbid")
    settings: Settings = Settings()
    leave_out: list[Kind] = []


def _known(ticket: str) -> str:
    if ticket not in BY_ID:
        raise HTTPException(404, "There is no such ticket.")
    return ticket


@app.post("/api/tickets/{ticket}")
def look(ticket: str, body: Look) -> dict:
    if {"outside", "sbc"} <= set(body.leave_out):
        raise HTTPException(422, "Keep at least one capture. Without packets there is nothing to read.")
    return desk.open_call(_known(ticket), body.settings, frozenset(body.leave_out))


@app.get("/api/tickets/{ticket}/evidence/{kind}")
def evidence(ticket: str, kind: Kind) -> Response:
    data = getattr(desk.evidence(_known(ticket), Settings(peak_calls=1)), kind)
    capture = isinstance(data, bytes)
    return Response(data if capture else data.encode(),
                    media_type="application/vnd.tcpdump.pcap" if capture else "text/plain; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{ticket}-{FILE_NAMES[kind]}"'})


def _addresses(text: str) -> frozenset[str]:
    parts = text.replace(",", " ").split()
    for part in parts:
        numbers = part.split(".")
        if len(numbers) != 4 or not all(n.isdecimal() and len(n) < 4 and int(n) < 256 for n in numbers):
            raise HTTPException(422, f"{part[:40]} is not an IPv4 address.")
    return frozenset(parts)


async def _capture(upload: UploadFile | None) -> bytes | None:
    if upload is None or not upload.filename:
        return None
    data = await upload.read(MAX_CAPTURE + 1)
    if len(data) > MAX_CAPTURE:
        raise HTTPException(413, f"{upload.filename[:80]} is larger than 8 MB. Save only the calls you need.")
    return data


@app.post("/api/check")
async def check(
    outside: Annotated[UploadFile | None, File()] = None, sbc: Annotated[UploadFile | None, File()] = None,
    firewall: Annotated[str, Form()] = "", contacts: Annotated[str, Form()] = "", flow: Annotated[str, Form()] = "",
    ours: Annotated[str, Form(max_length=400)] = "",
) -> dict:
    """Read the visitor's own files. They stay in memory for this request and are written nowhere."""
    if any(len(text) > MAX_TEXT for text in (firewall, contacts, flow)):
        raise HTTPException(413, "A log may have 1 MB. Cut it to the time of the calls.")
    files = Evidence(await _capture(outside), await _capture(sbc), firewall, contacts, flow)
    if files.outside is None and files.sbc is None:
        raise HTTPException(422, "Choose at least one capture file.")
    return await run_in_threadpool(_check, files, _addresses(ours))


def _check(files: Evidence, ours: frozenset[str]) -> dict:
    skipped: dict[str, dict[str, int]] = {}
    with reading:
        try:
            calls = diagnose(files, ours, skipped)
        except (CaptureError, LogError) as error:
            raise HTTPException(422, str(error)) from None
    notes = []
    for name, reasons in skipped.items():
        for reason, count in reasons.items():
            notes.append(f"{name}: {count:,} packets were not read ({reason}).")
    if not calls:
        raise HTTPException(422, "No call was found. The capture needs SIP over UDP, not encrypted. " + " ".join(notes))
    if len(calls) > MAX_CALLS:
        notes.append(f"The files hold {len(calls):,} calls. The first {MAX_CALLS} are shown.")
    return {"notes": notes, "calls": [{**c, "paper": record_text(c), "note": desk_note(c)} for c in calls[:MAX_CALLS]]}


@app.get("/api/tickets")
def tickets() -> dict:
    return {"settings": Settings().model_dump(), "tickets": [s.id for s in CALLS]}


WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
