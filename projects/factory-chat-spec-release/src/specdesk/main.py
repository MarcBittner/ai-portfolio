import hashlib
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from . import drafts, model, paste, sample
from .erp import Conflict, Erp, NoReply, request_key
from .fields import FIELDS
from .settle import evaluate

app = FastAPI(title="Factory chat spec release")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 1_500_000
erp = Erp()


class Refused(Exception):
    def __init__(self, status: int, code: str, en: str, zh: str) -> None:
        self.status, self.body = status, {"detail": en, "zh": zh, "code": code}


CONFLICT = (409, "conflict", "The ERP record is no longer the version this page holds. Nothing was written now.",
            "ERP记录已不是本页的版本，这次没有写入任何内容。")


class Both(BaseModel):
    en: str = Field(max_length=120)
    zh: str = Field(max_length=120)


class Message(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    id: str = Field(min_length=1, max_length=20)
    side: Literal["client", "factory", "us"]
    date: str = Field("", max_length=20)
    text: str = Field(min_length=1, max_length=4000)
    readings: list[dict] = Field([], max_length=20)


class Decision(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    kind: Literal["accept", "route", "set_aside", "confirm", "read"]
    field: str = Field("", max_length=30)
    value: float = 0
    to: Literal["client", "factory"] = "factory"
    claim: str = Field("", max_length=80)
    msg: str = Field("", max_length=20)
    reason: str = Field("", max_length=300)

    @model_validator(mode="after")
    def reason_given(self):
        if self.kind == "set_aside" and len(self.reason.strip()) < 3:
            raise ValueError("write down why the reading is wrong")
        return self


class Record(BaseModel):
    version: int = Field(1, ge=1, le=1_000_000)
    record: dict[str, str | int | float] = Field({}, max_length=20)

    @field_validator("record")
    @classmethod
    def known(cls, v):
        return {k: paste.value_for(k, x, "ERP record") for k, x in v.items()}


class Released(BaseModel):
    revision: int = Field(ge=1, le=1000)
    targets: dict[str, str | int | float] = Field(max_length=20)


class Item(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    sku: str = Field(min_length=1, max_length=40)
    name: Both
    unit: Literal["piece", "pair"]
    qty: int = Field(ge=1, le=10_000_000)
    max_price: float | None = Field(None, gt=0, le=1e7)
    max_lead: int | None = Field(None, ge=1, le=1000)
    required: list[str] = Field(max_length=20)
    messages: list[Message] = Field(max_length=260)
    decisions: list[Decision] = Field([], max_length=200)
    erp: Record
    released: Released | None = None

    @field_validator("required")
    @classmethod
    def fields_exist(cls, v):
        if bad := [f for f in v if f not in FIELDS]:
            raise ValueError(f"unknown field {bad[0][:30]}")
        return v

    @model_validator(mode="after")
    def ids_differ(self):
        if len({m.id for m in self.messages}) != len(self.messages):
            raise ValueError("two messages have the same id")
        if sum(len(m.text) for m in self.messages) > 120_000:
            raise ValueError("the conversation is longer than 120,000 characters")
        return self


class Items(BaseModel):
    items: list[Item] = Field(max_length=12)


class Release(BaseModel):
    tab: str = Field(pattern=r"^[A-Za-z0-9-]{8,60}$")
    item: Item
    fault: Literal["none", "lost_reply", "colleague"] = "none"


class Paste(BaseModel):
    conversation: str = Field(max_length=120_000)
    erp: str = Field("", max_length=4000)


class Text(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class Wording(BaseModel):
    item: Item
    to: Literal["client", "factory"]


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "The request must state its length.", "zh": "请求缺少长度。"}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is too much text for one request.", "zh": "一次提交的文字太多。"}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def plain_words(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(x) for x in first["loc"] if x not in ("body", "items", "item") and not isinstance(x, int))
    text = first["msg"].removeprefix("Value error, ")
    return JSONResponse({"detail": f"{where}: {text}" if where else text}, 422)


@app.exception_handler(paste.BadPaste)
async def bad_paste(_: Request, e: paste.BadPaste):
    return JSONResponse({"detail": str(e), "zh": e.zh}, 422)


@app.exception_handler(Refused)
async def refused(_: Request, e: Refused):
    return JSONResponse(e.body, e.status)


def visitor(request: Request) -> str:
    address = request.headers.get("x-forwarded-for", "").split(",")[0] or (request.client.host if request.client else "")
    return hashlib.sha256(address.encode()).hexdigest()[:16]


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    fields = [{"id": k, "label": f["label"], "code": f["erp"], "owner": f["owner"]} for k, f in FIELDS.items()]
    return {"items": sample.items(), "fields": fields, "model": model.connected() is not None}


@app.post("/api/evaluate")
def post_evaluate(body: Items) -> list[dict]:
    out = []
    for it in body.items:
        d = it.model_dump()
        ev = evaluate(d)
        out.append(ev | {"drafts": {k: v["text"] for k, v in drafts.build(d, ev).items()}})
    return out


@app.post("/api/release")
def post_release(body: Release) -> dict:
    item = body.item.model_dump()
    ev = evaluate(item)
    if ev["blockers"]:
        raise Refused(409, "open", "There are open points. The order cannot be released.", "还有未定的地方，不能放行。")
    sku, base = item["sku"], item["erp"]["version"]
    changes = {c["code"]: c["to"] for c in ev["changes"]}
    erp.open(body.tab, sku, base, item["erp"]["record"])
    if body.fault == "colleague":
        erp.edit_by_colleague(body.tab, sku)
    try:
        saved = erp.write(body.tab, sku, base, changes, request_key(sku, base, changes))
        if body.fault == "lost_reply":
            raise NoReply
    except Conflict:
        raise Refused(*CONFLICT) from None
    except NoReply:
        raise Refused(424, "no_answer", "The ERP did not answer. The changes may or may not be saved.", "ERP没有回应，可能存了也可能没存。") from None
    # An old request that is answered again must not release a record that has moved on since.
    if any(saved["record"].get(k) != v for k, v in ev["targets"].items() if k in changes):
        raise Refused(*CONFLICT)
    item["erp"] = {"version": saved["version"], "record": saved["record"]}
    after = evaluate(item)
    if after["changes"]:
        raise Refused(*CONFLICT)
    revision = (item["released"] or {"revision": 0})["revision"] + 1
    return {"erp": saved, "released": {"revision": revision, "targets": ev["targets"]},
            "sheet": drafts.order_sheet(item, saved["record"], saved["version"], revision)}


@app.post("/api/erp/read")
def read_erp(body: Release) -> dict:
    erp.open(body.tab, body.item.sku, body.item.erp.version, body.item.erp.record)
    return erp.read(body.tab, body.item.sku)


@app.post("/api/paste")
def post_paste(body: Paste) -> dict:
    return paste.conversation(body.conversation) | {"record": paste.record(body.erp)}


@app.post("/api/model/message")
def model_message(body: Text, request: Request) -> dict:
    return model.read_message(body.text, visitor(request))


@app.post("/api/model/draft")
def model_draft(body: Wording, request: Request) -> dict:
    d = body.item.model_dump()
    draft = drafts.build(d, evaluate(d)).get(body.to)
    if not draft:
        raise Refused(409, "open", "There is nothing to ask them now.", "现在没有要问对方的。")
    return model.word(body.to, draft, visitor(request))


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
