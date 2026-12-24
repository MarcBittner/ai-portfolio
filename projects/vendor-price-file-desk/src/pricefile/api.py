import uuid
from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from django.db.models import Count
from django.http import HttpRequest, HttpResponse
from ninja import File, Form, Header, NinjaAPI, Schema
from ninja.errors import HttpError, ValidationError
from ninja.files import UploadedFile
from pydantic import Field

from . import email_note, engine, grid, sample, store
from .models import Load, Vendor

api = NinjaAPI(title="Vendor price file desk", version="1", docs_url=None)
NO_FILE = File(None)
UNTOUCHED = "Change the text and press Read this email to read it again."
Space = Annotated[uuid.UUID, Header(alias="X-Workspace")]


class Message(Schema):
    detail: str


class LoadOut(Schema):
    id: int
    vendor: str
    file_id: str
    file_name: str
    at: datetime
    prices: int
    costs: int
    stopped: int
    held: int


class FileOut(Schema):
    id: str
    vendor: str
    label: str
    file_name: str
    lines: int
    email: str


class VendorOut(Schema):
    key: str
    name: str
    version: int
    skus: int
    loaded: list[str]
    last_load: LoadOut | None


class DeskOut(Schema):
    vendors: list[VendorOut]
    files: list[FileOut]


class GridOut(Schema):
    name: str
    grid: list[list[str]]


class ClaimIn(Schema):
    collection: str = Field(max_length=80)
    quote: str = Field(max_length=500)


class EmailIn(Schema):
    vendor: str
    text: str = Field(max_length=email_note.MAX_EMAIL)


class EmailOut(Schema):
    claims: list[ClaimIn]
    ended: list[str]
    carton_quote: str
    source: Literal["model", "rules"]
    note: str
    thrown: list[str]


class AnswersIn(Schema):
    cost: str | None = Field(None, max_length=250)
    carton: dict[str, Literal["carton", "each"]] | None = None
    missing: Literal["stop", "keep"] | None = None


class CheckIn(Schema):
    """Either a sample file by name, or the reader's own rows. The server keeps neither."""

    vendor: str
    file_id: str | None = None
    file_name: str = Field("", max_length=200)
    grid: list[list[str]] | None = None
    email: str = Field("", max_length=email_note.MAX_EMAIL)
    claims: list[ClaimIn] | None = Field(None, max_length=50)
    answers: AnswersIn = AnswersIn()
    typed: dict[str, Decimal] = Field(default_factory=dict, max_length=5000)
    move_limit: float = Field(25, ge=1, le=500)
    margin_limit: float = Field(25, ge=0, le=95)


class LoadIn(CheckIn):
    version: int
    key: uuid.UUID


class UndoIn(Schema):
    vendor: str
    load: int


class StepsOut(Schema):
    file_cost: Decimal
    carton: int
    cost: Decimal
    freight: Decimal
    landed: Decimal
    markup: Decimal
    marked: Decimal
    map: Decimal | None
    list: Decimal
    sale: int
    after_sale: Decimal
    price: Decimal
    margin: Decimal


class RowOut(Schema):
    line: int
    sku: str
    file_sku: str
    name: str
    collection: str
    state: str
    reason: str
    note: str
    old_cost: Decimal | None
    cost: Decimal | None
    old_price: Decimal | None
    price: Decimal | None
    map: Decimal | None
    units30: int
    typed: bool
    steps: StepsOut | None


class SummaryOut(Schema):
    up: int
    down: int
    cost_only: int
    same: int
    held: int
    missing: int
    stop: int
    new: int
    repaired: int
    writes: int
    margin30_loaded: Decimal
    margin30_waiting: Decimal


class CheckOut(Schema):
    version: int
    ready: bool
    header_line: int
    sku_column: str
    carton_column: str
    map_column: str
    typical: Decimal
    questions: list[dict[str, Any]]
    rows: list[RowOut]
    summary: SummaryOut
    ask_vendor: str
    email: EmailOut


@api.exception_handler(store.Conflict)
def _conflict(request: HttpRequest, e: store.Conflict) -> HttpResponse:
    return api.create_response(request, {"detail": str(e)}, status=409)


@api.exception_handler(ValueError)
def _unusable(request: HttpRequest, e: ValueError) -> HttpResponse:
    return api.create_response(request, {"detail": str(e)}, status=422)


@api.exception_handler(ValidationError)
def _invalid(request: HttpRequest, e: ValidationError) -> HttpResponse:
    first = e.errors[0] if e.errors else {}
    where = ".".join(str(x) for x in first.get("loc", [])[2:]) or "The request"
    return api.create_response(request, {"detail": f"{where}: {first.get('msg', 'is not valid')}"}, status=422)


def _vendor(space: uuid.UUID, key: str) -> Vendor:
    store.ensure(space)
    vendor = Vendor.objects.filter(workspace_id=space, key=key).first()
    if vendor is None:
        raise HttpError(404, "There is no such vendor.")
    return vendor


def _out(load: Load) -> LoadOut:
    return LoadOut(id=load.pk, vendor=load.vendor.key, file_id=load.file_id, file_name=load.file_name, at=load.at,
                   prices=load.prices, costs=load.costs, stopped=load.stopped, held=load.held)


def _reading(body: CheckIn, collections: list[str]) -> email_note.Reading:
    """Claims come back from the browser, so they are held against the email again on every check."""
    if body.claims is None:
        return email_note.by_rules(body.email, collections, UNTOUCHED)
    good, thrown = email_note.verified([asdict_claim(c) for c in body.claims], body.email, collections)
    return email_note.Reading(good, "", "rules", "", thrown)


def asdict_claim(c: ClaimIn) -> dict[str, str]:
    return {"collection": c.collection, "quote": c.quote}


def _check(body: CheckIn, shelf: store.Shelf) -> tuple[engine.Check, email_note.Reading]:
    if body.file_id:
        file = sample.files().get(body.file_id)
        if file is None or file.vendor != shelf.vendor.key:
            raise HttpError(404, "There is no such file for this vendor.")
        rows = file.grid
    else:
        rows = grid.clean(body.grid or [])
    if any(not c.is_finite() or not 0 < c < 1_000_000 for c in body.typed.values()):
        raise ValueError("A cost must be an amount between 0.01 and 999,999.")
    reading = _reading(body, shelf.collections)
    result = engine.check(
        rows, shelf.items, shelf.terms, shelf.saved, answers=body.answers.dict(exclude_none=True),
        typed={k: engine.cents(v) for k, v in body.typed.items()}, ended=reading.ended,
        limits=engine.Limits(body.move_limit, body.margin_limit))
    return result, reading


@api.get("/desk", response=DeskOut)
def desk(request: HttpRequest, space: Space) -> DeskOut:
    store.ensure(space)
    vendors = []
    for v in Vendor.objects.filter(workspace_id=space).annotate(skus=Count("products")).order_by("id"):
        loads = list(v.loads.filter(undone=False).select_related("vendor").order_by("id"))
        last = loads[-1] if loads else None
        vendors.append(VendorOut(key=v.key, name=v.name, version=v.version, skus=v.skus,
                                 loaded=[x.file_name for x in loads],
                                 last_load=_out(last) if last else None))
    files = [FileOut(id=f.id, vendor=f.vendor, label=f.label, file_name=f.file_name, lines=len(f.grid), email=f.email)
             for f in sample.files().values()]
    return DeskOut(vendors=vendors, files=files)


@api.post("/check", response={200: CheckOut, 404: Message, 422: Message})
def check(request: HttpRequest, body: CheckIn, space: Space) -> dict[str, Any]:
    shelf = store.shelf(_vendor(space, body.vendor))
    result, reading = _check(body, shelf)
    summary = {**asdict(result.summary), "writes": result.summary.writes}
    return {**{k: getattr(result, k) for k in ("ready", "header_line", "sku_column", "carton_column", "map_column",
                                               "typical", "rows", "ask_vendor")},
            "version": shelf.vendor.version, "questions": [asdict(q) for q in result.questions], "summary": summary,
            "email": _email(reading)}


@api.post("/load", response={200: LoadOut, 404: Message, 409: Message, 422: Message})
def load(request: HttpRequest, body: LoadIn, space: Space) -> LoadOut:
    _vendor(space, body.vendor)
    name = sample.files()[body.file_id].file_name if body.file_id in sample.files() else body.file_name or "Your file"
    return _out(store.load(space, body.vendor, body.version, body.key, body.file_id or "", name,
                           lambda shelf: _check(body, shelf)[0]))


@api.post("/undo", response={200: LoadOut, 404: Message, 409: Message})
def undo(request: HttpRequest, body: UndoIn, space: Space) -> LoadOut:
    _vendor(space, body.vendor)
    return _out(store.undo(space, body.vendor, body.load))


@api.post("/reset", response={200: Message})
def reset(request: HttpRequest, space: Space) -> dict[str, str]:
    store.reset(space)
    return {"detail": "The sample store is back to its first state."}


@api.post("/read", response={200: GridOut, 422: Message})
def read(request: HttpRequest, text: str = Form(""), file: UploadedFile | None = NO_FILE) -> dict[str, Any]:
    """Splits a file into rows and hands them back. Nothing is stored."""
    if file is not None:
        if (file.size or 0) > grid.MAX_BYTES:
            raise ValueError("The file is larger than 3 MB.")
        return {"name": (file.name or "Your file")[:200], "grid": grid.parse(file.read(), file.name or "")}
    return {"name": "Pasted rows", "grid": grid.parse(text.encode(), "pasted")}


def _email(r: email_note.Reading) -> dict[str, Any]:
    return {"claims": [asdict(c) for c in r.claims], "ended": r.ended, "carton_quote": r.carton_quote,
            "source": r.source, "note": r.note, "thrown": r.thrown}


@api.post("/email", response={200: EmailOut, 404: Message, 422: Message})
def email(request: HttpRequest, body: EmailIn, space: Space) -> dict[str, Any]:
    return _email(email_note.read(body.text, store.shelf(_vendor(space, body.vendor)).collections))


@api.get("/files/{file_id}/download")
def download(request: HttpRequest, file_id: str) -> HttpResponse:
    file = sample.files().get(file_id)
    if file is None:
        raise HttpError(404, "There is no such file.")
    return HttpResponse(sample.as_csv(file.grid), content_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="{file.file_name}"', "Cache-Control": "private, no-store"})
