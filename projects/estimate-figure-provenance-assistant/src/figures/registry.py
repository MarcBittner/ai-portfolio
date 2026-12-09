"""One definition of each figure. Tools and the app grid both read these; nothing else computes a number."""

from dataclasses import dataclass, field

from . import data
from .data import Estimate, Line


@dataclass
class Figure:
    id: str
    name: str
    value: int
    kind: str  # "cents" or "rate" (cents per unit)
    unit: str = ""
    definition: str = ""
    sources: list[str] = field(default_factory=list)
    app_ref: tuple | None = None

    def show(self) -> str:
        if self.kind == "rate":
            return f"{data.usd(self.value)}/{self.unit}"
        return data.usd(self.value)


def extended(line: Line) -> int:
    return line.qty * line.unit_cents


def direct(est: Estimate) -> int:
    return sum(extended(ln) for ln in est.lines)


def total_of_direct(d: int) -> int:
    return d + d * data.MARKUP_BP // 10000 + d * data.CONTINGENCY_BP // 10000


def total(est: Estimate, drift: bool = False) -> int:
    d = direct(est)
    return d if drift else total_of_direct(d)


def trade_lines(est: Estimate, trade: str) -> list[Line]:
    return [ln for ln in est.lines if ln.trade == trade and ln.unit == data.PRIMARY_UNIT[trade]]


def unit_rate(lines: list[Line]) -> int:
    qty = sum(ln.qty for ln in lines)
    return round(sum(extended(ln) for ln in lines) / qty) if qty else 0


class Numberer:
    def __init__(self) -> None:
        self.items: list[Figure] = []

    def add(self, name: str, value: int, kind: str, **kw) -> str:
        f = Figure(f"F{len(self.items) + 1}", name, value, kind, **kw)
        self.items.append(f)
        return "{" + f.id + "}"


TOTAL_DEF = "direct cost + 11% overhead and profit + 3% contingency"
