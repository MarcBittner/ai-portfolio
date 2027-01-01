"""The visitor's change: a quantity, a price, an item number or the stock, then a new PDF."""

import copy
from decimal import Decimal

from pydantic import BaseModel, Field

from .data import CATALOG, MAILS, XREF

UNKNOWN_ITEM = "ZZ-999"


class Change(BaseModel):
    line: int = Field(1, ge=1, le=20)
    qty: int | None = Field(None, ge=1, le=100_000)
    price: Decimal | None = Field(None, ge=Decimal("0.01"), le=Decimal(99999), decimal_places=2)
    item: str | None = Field(None, max_length=12)
    stock_boxes: int | None = Field(None, ge=0, le=10_000)
    send_as: str = Field("new", pattern="^(new|revision|same)$")


def item_options(customer: str) -> list[str]:
    own = list(XREF.get(customer, {}))
    return (own or list(CATALOG)) + [UNKNOWN_ITEM]


def changed_params(mail: str, change: Change, standing: dict) -> dict:
    """`standing` maps PO number to the revision already taken in."""
    params = copy.deepcopy(MAILS[mail][1])
    if change.line > len(params["lines"]):
        raise ValueError("This order has no such line.")
    line = params["lines"][change.line - 1]
    if change.item is not None:
        if change.item not in item_options(params["customer"]):
            raise ValueError("That item number is not in the list.")
        line[0] = change.item
    if change.qty is not None:
        line[1] = change.qty
    if change.price is not None:
        line[3] = f"{change.price:.2f}"
    po = params["po"]
    if po in standing and change.send_as == "new":
        params["po"] = next(f"{po}-{n}" for n in range(2, 99) if f"{po}-{n}" not in standing)
        params.pop("revision", None)
    elif po in standing and change.send_as == "revision":
        params["revision"] = standing[po] + 1
    elif po in standing:
        params["revision"] = standing[po]
        if standing[po] == 1:
            params.pop("revision")
    return params


def sku_of(mail: str, line: int, item: str | None) -> str | None:
    params = MAILS[mail][1]
    item = item or params["lines"][line - 1][0]
    sku = XREF.get(params["customer"], {}).get(item, item)
    return sku if sku in CATALOG else None
