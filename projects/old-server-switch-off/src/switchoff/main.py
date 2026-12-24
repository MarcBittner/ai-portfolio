"""The web side. It keeps nothing: the files stay in the visitor's browser and are sent along with each question."""

import ipaddress
import os
import re
from dataclasses import asdict
from datetime import date
from pathlib import Path
from threading import Lock
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator
from starlette.exceptions import HTTPException

from .finder import SOURCES, TooMany
from .judge import Case, judge
from .names import Server
from .plan import BLIND, write

HERE = Path(__file__).resolve().parent
DIST = Path(os.environ.get("WEB_DIST", HERE.parents[1] / "web" / "dist"))
LIMIT = 8_000_000
Source = Literal[tuple(SOURCES)]
Files = dict[Source, Annotated[str, Field(max_length=3_000_000)]]
Day = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 1, 1))]
NAMES = {"dhcp": "dhcp.xml", "gpo": "gpo.xml", "zone": "zone.dns", "nps": "nps.xml", "firewall": "firewall.conf",
         "devices": "devices.csv", "roles": "roles.txt", "fsmo": "fsmo.txt"}

FIELDS = {("old", "name"): "The old server's name", ("old", "ip"): "The old server's address",
          ("new", "name"): "The new server's name", ("new", "ip"): "The new server's address", ("domain",): "The domain"}
DAYS = {("start",): "The first day of work", ("off",): "The switch-off day", ("later_on",): "The day of the later files"}


class ServerIn(BaseModel):
    name: str
    ip: str

    @field_validator("name")
    @classmethod
    def host_name(cls, value: str) -> str:
        value = value.strip()
        if not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?", value):
            raise ValueError("can hold letters, digits and hyphens, up to 63 of them, and no dots")
        return value

    @field_validator("ip")
    @classmethod
    def address(cls, value: str) -> str:
        try:
            return str(ipaddress.IPv4Address(value.strip()))
        except ValueError:
            raise ValueError(f'is "{value[:40]}", which is not an IPv4 address such as 10.20.0.10') from None


class CaseIn(BaseModel):
    old: ServerIn
    new: ServerIn
    domain: str
    files: Files
    later: Files = {}
    later_on: Day | None = None
    marks: dict[str, Day] = Field(default={}, max_length=5000)
    start: Day
    off: Day
    hand_days: int = Field(default=3, ge=0, le=60)
    takes_address: bool = False

    @field_validator("domain")
    @classmethod
    def dns_name(cls, value: str) -> str:
        value = value.strip().strip(".").lower()
        if not re.fullmatch(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", value):
            raise ValueError(f'is "{value[:40]}", which is not a domain name such as corp.example')
        return value

    @model_validator(mode="after")
    def two_servers(self) -> "CaseIn":
        if self.old.name.lower() == self.new.name.lower():
            raise ValueError("the old and the new server have the same name")
        if self.old.ip == self.new.ip:
            raise ValueError("the two servers have the same address. To keep the address, choose that the new server "
                             "takes it over, and give the address it has now")
        if self.off < self.start:
            raise ValueError("the switch-off day is before the first day of work")
        if self.later and not self.later_on:
            raise ValueError("say on which day the later files were made")
        return self

    def case(self) -> Case:
        return Case(
            Server(self.old.name, self.domain, self.old.ip), Server(self.new.name, self.domain, self.new.ip),
            self.files, self.start, self.off, self.later, self.later_on, self.marks, self.hand_days,
            self.takes_address,
        )


def _folder(name: str) -> dict[str, str]:
    return {k: (HERE / name / f).read_text() for k, f in NAMES.items() if (HERE / name / f).exists()}


SAMPLE = {
    "old": {"name": "DC01", "ip": "10.20.0.10"},
    "new": {"name": "DC03", "ip": "10.20.0.12"},
    "domain": "corp.example",
    "start": "2027-01-11",
    "off": "2027-01-15",
    "hand_days": 3,
    "takes_address": False,
    "marks": {},
    "files": _folder("samples"),
    "later": {},
    "later_on": None,
}
AFTER = {"later": _folder("samples/after"), "later_on": "2027-01-13"}


def create_app(dist: Path = DIST) -> FastAPI:
    app = FastAPI(title="Old server switch-off check")
    # Large exports take most of the memory this service has, so they are read one after the other.
    one_at_a_time = Lock()

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        first = error.errors()[0]
        if first["type"] == "json_invalid":
            return JSONResponse({"error": "This is not a request this service can read."}, 422)
        field = tuple(str(p) for p in first["loc"][1:])
        if first["type"] == "string_too_long" and field[0] in ("files", "later"):
            return JSONResponse({"error": f"{SOURCES.get(field[1], field[1])} is over 3 MB."}, 422)
        if field[:1] in DAYS and first["type"] != "missing":
            return JSONResponse({"error": f"{DAYS[field[:1]]} has to be a date from 2000 to 2100."}, 422)
        if field in FIELDS and first["type"] == "value_error":
            return JSONResponse({"error": f"{FIELDS[field]} {first['msg'].removeprefix('Value error, ')}."}, 422)
        where = ".".join(field)
        text = first["msg"].removeprefix("Value error, ")
        return JSONResponse({"error": f"{where}: {text}" if where else text[:1].upper() + text[1:] + "."}, 422)

    @app.exception_handler(HTTPException)
    async def lost(request: Request, error: HTTPException) -> Response:
        if request.method == "GET" and not request.url.path.startswith(("/api/", "/assets/")):
            return RedirectResponse("/", 303)
        text = "There is nothing at this address." if error.status_code == 404 else "This address does not work that way."
        return JSONResponse({"error": text}, error.status_code)

    @app.exception_handler(TooMany)
    async def too_many(_: Request, error: TooMany) -> JSONResponse:
        return JSONResponse({"error": str(error)}, 422)

    @app.middleware("http")
    async def frame(request: Request, call_next):
        if request.method == "POST":
            size = request.headers.get("content-length", "")
            if not size.isdigit():
                return JSONResponse({"error": "The request has to say how long it is."}, 411)
            if int(size) > LIMIT:
                return JSONResponse({"error": "The files are over 8 MB together."}, 413)
        response = await call_next(request)
        hashed = request.url.path.startswith("/assets/") and response.status_code == 200
        response.headers["Cache-Control"] = ("public, max-age=31536000, immutable" if hashed else "private, no-store")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/sample")
    def sample() -> dict:
        return {"case": SAMPLE, "after": AFTER, "sources": SOURCES,
                "blind": [{"what": w, "command": c} for w, c in BLIND]}

    @app.post("/api/check")
    def check(body: CaseIn) -> dict:
        with one_at_a_time:
            return asdict(judge(body.case()))

    @app.post("/api/plan")
    def plan(body: CaseIn) -> Response:
        case = body.case()
        name = f"switch-off-{case.old.name.lower()}.md"
        with one_at_a_time:
            text = write(case, judge(case))
        return Response(text, media_type="text/markdown; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    app.mount("/", StaticFiles(directory=dist, html=True, check_dir=False), name="web")
    return app


app = create_app()
