"""HTTP around the rules. A box lives in memory; the page keeps the journal and brings it back after a restart."""
import json
import os
import re
import threading
import uuid
from collections import OrderedDict
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, TypeAdapter, ValidationError, model_validator

from . import domain

DIST = Path(os.environ.get("WEB_DIST") or Path(__file__).resolve().parents[2] / "web" / "dist")
MAX_BOXES, MAX_OPS, MAX_BODY = 500, 400, 200_000
MAX_OPS_IN_ALL = 20_000  # keeps a full server inside the 128 MB of oracle.conf
SKUS = tuple(domain.sample()["catalog"])

Sku = Literal[SKUS]
OpId = Annotated[str, Field(pattern=r"^[\w-]{1,40}$")]
Qty = Annotated[StrictInt, Field(ge=0, le=domain.MAX_QTY)]


class Op(BaseModel):
    model_config = ConfigDict(extra="forbid")
    op_id: OpId


class Edit(Op):
    type: Literal["edit"]
    device: Literal["phone", "laptop"]
    box: Annotated[int, Field(ge=1, le=10_000)]
    sku: Sku
    field: Literal["qty", "swap"]
    base: StrictBool | Qty
    value: StrictBool | Qty
    price_seen: Annotated[int, Field(ge=1, le=100_000)]
    answers: OpId | None = None

    @model_validator(mode="after")
    def value_fits_field(self):
        wanted = bool if self.field == "swap" else int
        if type(self.base) is not wanted or type(self.value) is not wanted:
            raise ValueError(f"{self.field} takes {'yes or no' if wanted is bool else 'a number'}")
        return self


class Price(Op):
    type: Literal["price"]
    sku: Sku
    value: Annotated[int, Field(ge=1, le=100_000)]


class Stock(Op):
    type: Literal["stock"]
    sku: Sku
    value: Annotated[int, Field(ge=0, le=9_999)]


class Cutoff(Op):
    type: Literal["cutoff"]
    box: Annotated[int, Field(ge=1, le=10_000)]


AnyOp = TypeAdapter(Annotated[Edit | Price | Stock | Cutoff, Field(discriminator="type")])
Journal = TypeAdapter(list[Annotated[Edit | Price | Stock | Cutoff, Field(discriminator="type")]])


class Box:
    def __init__(self, journal: list[dict]):
        self.epoch = uuid.uuid4().hex[:12]
        self.journal: list[dict] = []
        self.state = domain.sample()
        for op in journal:
            self.add(op)

    def add(self, op: dict) -> dict:
        fresh = op["op_id"] not in self.state["answers"]
        if fresh and len(self.journal) >= MAX_OPS:
            raise HTTPException(422, "This box has a very long history. Press Reset sample data to go on.")
        answer = domain.apply(self.state, op)
        if fresh:
            self.journal.append(op)
        return answer

    def view(self) -> dict:
        state = {k: v for k, v in self.state.items() if k != "answers"}
        return {"epoch": self.epoch, "seq": len(self.journal), "state": state, "quote": domain.quote(self.state),
                "journal": self.journal, "answers": [self.state["answers"][op["op_id"]]["answer"]["kind"] for op in self.journal],
                "last_write_wins": domain.last_write_wins(self.journal)}


boxes: "OrderedDict[str, Box]" = OrderedDict()
lock = threading.Lock()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(ValidationError)
def invalid(_: Request, exc: ValidationError) -> JSONResponse:
    first = exc.errors()[0]
    where = ".".join(str(p) for p in first["loc"][1:]) or "request"
    return JSONResponse({"detail": f"{where}: {first['msg']}"}, 422)


@app.exception_handler(domain.Misuse)
def misuse(_: Request, exc: domain.Misuse) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, 422)


async def body(request: Request) -> object:
    raw = b""
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BODY:
            raise HTTPException(413, "The request is too large.")
    try:
        return json.loads(raw)
    except ValueError:
        raise HTTPException(422, "The request is not valid JSON.") from None


def make_room() -> None:
    """Drops the boxes unused for longest. Their pages bring the journal back with the next request."""
    while len(boxes) > MAX_BOXES or (len(boxes) > 1 and sum(len(b.journal) for b in boxes.values()) > MAX_OPS_IN_ALL):
        boxes.popitem(last=False)


def find(sid: str) -> Box:
    box = boxes.get(sid)
    if not box:
        raise HTTPException(404, "The server does not know this box. Send its journal to bring it back.")
    boxes.move_to_end(sid)
    return box


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/box/{sid}")
def read(sid: str) -> dict:
    with lock:
        return find(sid).view()


@app.put("/api/box/{sid}")
async def bring(sid: str, request: Request) -> dict:
    if not re.fullmatch(r"[a-z0-9]{16,40}", sid):
        raise HTTPException(422, "A box id has 16 to 40 lower case letters and digits.")
    data = await body(request)
    journal = Journal.validate_python(data.get("journal") if isinstance(data, dict) else None)
    with lock:
        if sid not in boxes:
            boxes[sid] = Box([op.model_dump() for op in journal])
            make_room()
        return find(sid).view()


@app.post("/api/box/{sid}/ops")
async def operate(sid: str, request: Request) -> dict:
    op = AnyOp.validate_python(await body(request)).model_dump()
    with lock:
        box = find(sid)
        outcome = box.add(op)
        make_room()
        return {"outcome": outcome, "view": box.view()}


@app.delete("/api/box/{sid}")
def forget(sid: str) -> dict:
    with lock:
        boxes.pop(sid, None)
    return {"forgotten": True}


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    hashed = path.startswith("/assets/") and response.status_code == 200
    response.headers["Cache-Control"] = ("public, max-age=31536000, immutable" if hashed
                                         else "private, no-store" if path.startswith("/api/") else "no-cache")
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


app.mount("/", StaticFiles(directory=DIST, html=True, check_dir=False))
