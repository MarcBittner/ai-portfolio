"""HTTP API. Nothing a visitor sends is kept: the browser holds the exports and sends them with every question."""
import os
from functools import cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ticket
from .access import View
from .bundle import FILE_NAMES, BadExport, Bundle, dump, parse
from .fixes import apply, changes, describe
from .gate import Limits, report, trace

HERE = Path(__file__).parent
WEB = Path(os.environ.get("WEB_DIST", HERE.parents[1] / "web" / "dist"))
MAX_BYTES = 2_000_000
MAX_PAIRS = 20_000
SAMPLES = {
    "1-launch": ("Halden Pryce", "Self-serve setup, launch on Thursday"),
    "2-migration": ("Marlowe Tench", "Old managed integration moving to the self-serve setup"),
    "3-trial": ("Quill Boyd", "Private data trial"),
}

app = FastAPI(title="DMS wall go-live gate")


class TooBig(Exception):
    pass


class BodyLimit:
    """Counts the bytes as they arrive, because a client can leave the length out."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.inner(scope, receive, send)
        size, body, more = 0, [], scope["method"] in ("POST", "PUT", "PATCH")
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > MAX_BYTES:
                return await JSONResponse({"detail": "The exports are larger than 2 MB. Cut them to a pilot group."},
                                          413)(scope, receive, send)
            body.append(chunk)
            more = message.get("more_body", False)
        first = [{"type": "http.request", "body": b"".join(body), "more_body": False}]

        async def replay():
            return first.pop() if first else await receive()

        return await self.inner(scope, replay, send)


app.add_middleware(BodyLimit)


class Exports(BaseModel):
    files: dict[str, str]
    missing_pct: float = Field(default=Limits.missing_pct, ge=0, le=100)
    wall_hours: float = Field(default=Limits.wall_hours, gt=0, le=720)

    def limits(self) -> Limits:
        return Limits(self.missing_pct, self.wall_hours)


class Repair(Exports):
    fix: str = Field(max_length=200)


class Pair(Exports):
    person: str = Field(max_length=200)
    doc: str = Field(max_length=200)


def read(files: dict[str, str]) -> Bundle:
    try:
        b = parse(files)
        v = View(b)
    except BadExport as e:
        raise HTTPException(422, str(e)) from None
    if len(v.people) * len(v.documents) > MAX_PAIRS:
        raise HTTPException(422, f"{len(v.people)} people and {len(v.documents)} documents are too many for this "
                                 f"demo. The limit is {MAX_PAIRS:,} pairs. Cut the exports to a pilot group.")
    return b


@cache
def samples() -> list[dict]:
    out = []
    for key, (name, stage) in SAMPLES.items():
        files = {n: (HERE / "samples" / key / n).read_text() for n in FILE_NAMES}
        out.append({"id": key, "name": name, "stage": stage, "files": files})
    return out


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "samples": len(samples())}


@app.get("/api/samples")
def get_samples() -> dict:
    return {"samples": samples(), "limits": {"missing_pct": Limits.missing_pct, "wall_hours": Limits.wall_hours},
            "file_names": FILE_NAMES}


@app.post("/api/check")
def check(body: Exports) -> dict:
    return report(read(body.files), body.limits())


@app.post("/api/repair")
def repair(body: Repair) -> dict:
    before = read(body.files)
    try:
        after = apply(before, body.fix, body.wall_hours)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    return {"files": dump(after), "changes": changes(before, after), "fix": describe(body.fix, body.wall_hours),
            "report": report(after, body.limits())}


@app.post("/api/trace")
def get_trace(body: Pair) -> dict:
    try:
        return trace(read(body.files), body.person, body.doc)
    except KeyError as e:
        raise HTTPException(404, e.args[0]) from None


@app.post("/api/ticket")
def get_ticket(body: Pair, request: Request) -> dict:
    b = read(body.files)
    v = View(b)
    if body.person not in v.employee or body.doc not in v.documents:
        raise HTTPException(404, f"no such person or document: {body.person}, {body.doc}")
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    try:
        return ticket.write(b, body.person, body.doc, visitor)
    except BadExport as e:
        raise HTTPException(422, str(e)) from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
