"""The fixed shape each kind of paper is read into. Every field carries the exact words it was read from."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

Line = Literal["framing", "roof", "plumbing", "wiring", "windows", "site"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Field(Strict):
    value: str
    words: str


class BillLine(Strict):
    work: str
    amount: str
    words: str


class Bill(Strict):
    is_bill: bool
    tradesperson: Field
    number: Field
    place_of_work: Field
    work_from: Field
    work_to: Field
    lines: list[BillLine]
    total: Field


class AskedLine(Strict):
    budget_line: Line
    amount: str
    words: str
    bill_numbers: list[str]


class Moved(Strict):
    from_line: Line
    to_line: Line
    amount: str
    words: str


class Request(Strict):
    house: Field
    lines: list[AskedLine]
    asked_now: Field
    money_moved: list[Moved]


class Seen(Strict):
    budget_line: Line
    finding: Literal["done", "not_done"]
    words: str


class Inspection(Strict):
    house: Field
    visit_date: Field
    items: list[Seen]


class Waiver(Strict):
    tradesperson: Field
    house: Field
    amount: Field
    through_date: Field


MODELS = {"bill": Bill, "request": Request, "inspection": Inspection, "waiver": Waiver}
