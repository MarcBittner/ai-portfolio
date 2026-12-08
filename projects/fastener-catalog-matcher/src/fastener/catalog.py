"""Synthetic fastener catalog. SKU ids are readable: FAMILY-THREAD[-LENGTH]-GRADE-FINISH."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Sku:
    id: str
    family: str
    thread: str
    length: float | None
    unit: str
    grade: str
    finish: str
    price: float
    stock: int

    @property
    def label(self) -> str:
        ln = "" if self.length is None else f" x {self.length:g} {self.unit}"
        return f"{FAMILY_NAME[self.family]} {self.thread}{ln}, grade {self.grade}, {FINISH_NAME[self.finish]}"


FAMILY_NAME = {"HHCS": "Hex head cap screw", "SHCS": "Socket head cap screw", "HEXBOLT": "Hex bolt",
               "NUT": "Hex nut", "WASHER": "Flat washer"}
FINISH_NAME = {"ZN": "zinc plated", "PL": "plain", "BO": "black oxide", "SS": "stainless"}

_METRIC_PRICE = {"M6": 0.06, "M8": 0.10, "M10": 0.17, "M12": 0.27}
_INCH_PRICE = {"1/4-20": 0.09, "3/8-16": 0.16, "1/2-13": 0.31}


def _build() -> list[Sku]:
    out: list[Sku] = []

    def add(family, thread, length, unit, grade, finish, base, mult, stock):
        ln = "" if length is None else f"-{length:g}"
        sid = f"{family}-{thread.replace('/', '_')}{ln}-{grade}-{finish}"
        price = base * mult * (1 + (0 if length is None else length / (60 if unit == "mm" else 3)))
        out.append(Sku(sid, family, thread, length, unit, grade, finish, round(price, 3), stock))

    metric = {"M6": "M6x1.0", "M8": "M8x1.25", "M10": "M10x1.5", "M12": "M12x1.75"}
    for m, thread in metric.items():
        for ln in (20, 30, 40, 60):
            for grade, finish, mult in (("8.8", "ZN", 1.0), ("8.8", "PL", 0.9), ("10.9", "BO", 1.35)):
                add("HHCS", thread, ln, "mm", grade, finish, _METRIC_PRICE[m], mult, 1800 if ln < 60 else 400)
    for m in ("M6", "M8", "M10"):
        for ln in (20, 30, 40):
            for grade, finish, mult in (("12.9", "BO", 1.5), ("A2-70", "SS", 2.6)):
                add("SHCS", metric[m], ln, "mm", grade, finish, _METRIC_PRICE[m], mult, 900)
    for thread, base in _INCH_PRICE.items():
        for ln in (1.0, 1.5, 2.0):
            for grade, finish, mult in (("5", "ZN", 1.0), ("8", "PL", 1.4)):
                add("HEXBOLT", thread, ln, "in", grade, finish, base, mult, 1200)
    for m, thread in metric.items():
        for grade, finish, mult in (("8", "ZN", 0.4), ("A2", "SS", 1.1)):
            add("NUT", thread, None, "mm", grade, finish, _METRIC_PRICE[m], mult, 5000)
            add("WASHER", thread, None, "mm", "HV200" if finish == "ZN" else "A2", finish, _METRIC_PRICE[m], mult * 0.3, 8000)
    for thread, base in _INCH_PRICE.items():
        for grade, finish, mult in (("5", "ZN", 0.4), ("18-8", "SS", 1.1)):
            add("NUT", thread, None, "in", grade, finish, base, mult, 3000)
    return out


CATALOG: list[Sku] = _build()
BY_ID: dict[str, Sku] = {s.id: s for s in CATALOG}
