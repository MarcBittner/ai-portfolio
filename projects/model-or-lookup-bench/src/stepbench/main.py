"""The web side. The server keeps no visitor state: each request carries its rules, prices and opened months."""
import os
import threading
import time
from collections import deque
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator
from starlette.exceptions import HTTPException

from . import desk, model
from .client import ACCOUNT, ACCOUNTS, ITEM, ITEMS, MONTHS
from .plan import Counts, Money, Route, StepMoney

WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web/dist"))
MAX_BYTES = 64_000
HOUR_CAP = int(os.environ.get("LLM_HOUR_CAP", "120"))

app = FastAPI(title="Model or lookup bench", docs_url=None, redoc_url=None, openapi_url=None)
SAMPLES = [
    {"label": "Old code", "sender": "jo.tait@brightwater.example", "received": "2027-01-04",
     "body": "Hi,\n\nPlease send:\n- 3 boxes of BV-15\n- 40 pcs CE-22\n\nPO 9921\nNeeded by 14/01/2027.\n\nThanks\nJo Tait\n"
             "Brightwater Heating"},
    {"label": "Item in words", "sender": "mia.kessel@kessel.example", "received": "2027-01-04",
     "body": "Morning, can you send us two boxes of 22 mm brass elbow? Order number 7710. Needed Thursday of next week.\n\n"
             "Thanks\nMia Kessel\nKessel Bathrooms"},
    {"label": "Month first", "sender": "casey.lindt@harlowfitout.example", "received": "2027-01-04",
     "body": "PO H5120 (replaces PO 5044)\n30 x CT-15\nNeeded by 2/1.\n\nThanks\nCasey Lindt\nHarlow Retail Fit-out"},
]
calls: deque[float] = deque()
calls_lock = threading.Lock()

Small = Annotated[int, Field(ge=0, le=5000)]


class Rule(BaseModel):
    kind: Literal["item", "date"]
    customer: str | None = None
    written: str | None = None
    enter: str

    @model_validator(mode="after")
    def known(self):
        if self.customer is not None and self.customer not in ACCOUNT:
            raise ValueError("That customer is not on file.")
        if self.kind == "item":
            if self.written not in ITEM or self.enter not in ITEM.keys() | {"ask"}:
                raise ValueError("Pick codes from the catalogue.")
            if self.written == self.enter:
                raise ValueError("The rule would change nothing: both codes are the same.")
        elif self.written is not None or self.enter not in ("month_first", "ask"):
            raise ValueError("A date rule reads the month first or asks the clerk.")
        return self


Rules = Annotated[list[Rule], Field(max_length=40)]


class Opened(BaseModel):
    month: int = Field(ge=1, lt=len(MONTHS))
    rules: Rules


class General(BaseModel):
    volume: float = Field(1400, ge=1, le=1_000_000, allow_inf_nan=False)
    hourly: float = Field(32, ge=1, le=1000, allow_inf_nan=False)
    slip: float = Field(0.1, ge=0, le=1, allow_inf_nan=False)
    model_price: float = Field(0.01, ge=0, le=100, allow_inf_nan=False)

    def money(self):
        return Money(**self.model_dump())


class Prices(BaseModel):
    minutes: float = Field(ge=0, le=600, allow_inf_nan=False)
    confirm: float = Field(ge=0, le=3600, allow_inf_nan=False)
    mistake: float = Field(ge=0, le=1_000_000, allow_inf_nan=False)
    rule_keep: float = Field(ge=0, le=1_000_000, allow_inf_nan=False)
    model_keep: float = Field(ge=0, le=1_000_000, allow_inf_nan=False)

    def money(self):
        return StepMoney(**self.model_dump())


class AllPrices(BaseModel):
    customer: Prices = Prices(**desk.DEFAULT_STEPS["customer"])
    po: Prices = Prices(**desk.DEFAULT_STEPS["po"])
    item: Prices = Prices(**desk.DEFAULT_STEPS["item"])
    quantity: Prices = Prices(**desk.DEFAULT_STEPS["quantity"])
    date: Prices = Prices(**desk.DEFAULT_STEPS["date"])


class State(BaseModel):
    rules: Rules = []
    opened: list[Opened] = Field([], max_length=len(MONTHS) - 1)
    money: General = General()
    steps: AllPrices = AllPrices()

    @model_validator(mode="after")
    def in_order(self):
        if [o.month for o in self.opened] != list(range(1, len(self.opened) + 1)):
            raise ValueError("Months are opened one after the other.")
        return self

    def parts(self):
        return ([r.model_dump() for r in self.rules],
                [{"month": o.month, "rules": [r.model_dump() for r in o.rules]} for o in self.opened],
                self.money.money(), {k: getattr(self.steps, k).money() for k in desk.STEPS})


class TryRule(State):
    rule: Rule


class StepOrders(State):
    step: Literal["customer", "po", "item", "quantity", "date"]


class Mail(State):
    sender: str = Field(max_length=200)
    received: date = Field(ge=date(2000, 1, 1), le=date(2100, 1, 1))
    body: str = Field(max_length=4000)

    @model_validator(mode="after")
    def not_empty(self):
        if not self.body.strip():
            raise ValueError("Paste the text of an order first.")
        return self


class Own(BaseModel):
    orders: int = Field(ge=1, le=5000)
    rule_answered: Small
    rule_wrong: Small
    rest_answered: Small
    rest_wrong: Small
    model_answered: Small
    model_wrong: Small
    money: General = General()
    step: Prices

    @model_validator(mode="after")
    def possible(self):
        self.counts()
        return self

    def counts(self):
        return Counts(self.orders, Route(self.rule_answered, self.rule_wrong), Route(self.rest_answered, self.rest_wrong),
                      Route(self.model_answered, self.model_wrong))


@app.exception_handler(RequestValidationError)
async def explain(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    where = [str(p) for p in first["loc"] if p != "body"]
    text = first["msg"].removeprefix("Value error, ")
    if first["type"] == "json_invalid":
        text = "The request could not be read."
    elif first["type"] == "string_too_long":
        field = {"body": "mail", "sender": "sender address"}.get(first["loc"][-1], "text")
        text = f"The {field} is too long: {first['ctx']['max_length']:,} characters at most."
    elif where[-1:] == ["received"]:
        text = "Enter the day the mail came."
    elif first["type"] != "value_error":
        text = f"{' '.join(where[-2:]).replace('_', ' ') or 'Input'}: {text}"
    return JSONResponse({"message": text}, 422)


@app.exception_handler(HTTPException)
async def lost(request: Request, exc: HTTPException):
    if request.url.path.startswith("/api/"):
        return JSONResponse({"message": "The server has no such address." if exc.status_code == 404 else
                             "The server cannot do that here."}, exc.status_code, exc.headers)
    return HTMLResponse('<!doctype html><html lang="en"><meta name="viewport" content="width=device-width">'
                        "<title>Page not found</title><body style=\"font:16px system-ui;margin:40px 20px\">"
                        '<h1>There is no page here</h1><p><a href="/">Open the bench</a></p>', exc.status_code, exc.headers)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"message": "The request has no length."}, 411)
        if int(size) > MAX_BYTES:
            return JSONResponse({"message": "That is too long."}, 413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; form-action 'self'")
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


def capped_ask(mail: dict):
    """The model bill is shared by all visitors, so calls are counted for the whole process."""
    if not model.connected():
        return model.ask(mail)
    now = time.monotonic()
    with calls_lock:
        while calls and now - calls[0] > 3600:
            calls.popleft()
        if len(calls) >= HOUR_CAP:
            return None, "The model has had all its calls for this hour."
        calls.append(now)
    return model.ask(mail)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/setup")
def setup():
    return {"accounts": [{"id": a["id"], "name": a["name"]} for a in ACCOUNTS], "items": ITEMS, "months": MONTHS,
            "money": desk.DEFAULT_MONEY, "steps": desk.DEFAULT_STEPS, "samples": SAMPLES,
            "model_connected": model.connected()}


@app.post("/api/plan")
def get_plan(state: State):
    return desk.plan(*state.parts())


@app.post("/api/try")
def get_try(req: TryRule):
    rules, opened, money, steps = req.parts()
    return desk.try_rule(rules, req.rule.model_dump(), opened, money, steps)


@app.post("/api/orders")
def get_orders(req: StepOrders):
    rules, opened, _, _ = req.parts()
    return {"step": req.step, "rows": desk.order_rows(req.step, rules, opened)}


@app.post("/api/read")
def get_read(req: Mail):
    mail = {"from": req.sender, "received": req.received.isoformat(), "subject": "", "body": req.body}
    return desk.read_mail(mail, *req.parts(), ask=capped_ask)


@app.post("/api/own")
def get_own(req: Own):
    return desk.own_step(req.counts(), req.money.money(), req.step.money())


if (WEB / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")


@app.get("/")
def page():
    index = WEB / "index.html"
    if not index.is_file():
        return JSONResponse({"message": "The page is not built. Run npm run build in web/."}, 404)
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
