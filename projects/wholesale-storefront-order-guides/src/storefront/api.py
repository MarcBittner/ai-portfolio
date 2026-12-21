from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import assist, cart, guide, pay, scanner, search
from .catalog import OPERATORS

app = FastAPI(title="wholesale-storefront-order-guides")
PAGE = Path(__file__).parent / "static" / "index.html"


class LineIn(BaseModel):
    sku: str
    qty: int = Field(ge=1, le=500)


class PriceIn(BaseModel):
    lines: list[LineIn] = Field(max_length=60)
    promo: str = Field("", max_length=20)


class AskIn(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    operator: str = "pizzeria"
    use_model: bool = True


class CheckoutIn(PriceIn):
    operator: str = "pizzeria"
    card: str = Field(max_length=25)
    key: str = Field(min_length=6, max_length=64)


class ScanIn(BaseModel):
    code: str = Field(max_length=40)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/operators")
def operators():
    return {k: v["name"] for k, v in OPERATORS.items()}


@app.get("/api/guide/{operator}")
def order_guide(operator: str):
    g = guide.order_guide(operator)
    if g is None:
        raise HTTPException(404, "unknown operator")
    return g


@app.get("/api/search")
def find(q: str = "", operator: str = ""):
    return search.search(q[:80], operator)


@app.post("/api/ask")
def ask(body: AskIn, request: Request):
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return assist.read_request(body.text, body.operator, body.use_model, visitor)


@app.post("/api/price")
def quote(body: PriceIn):
    return cart.price([x.model_dump() for x in body.lines], body.promo)


@app.post("/api/scan")
def scan(body: ScanIn):
    return scanner.scan(body.code)


@app.post("/api/checkout")
def checkout(body: CheckoutIn):
    return pay.checkout(body.operator, [x.model_dump() for x in body.lines], body.promo,
                        body.card, body.key)
