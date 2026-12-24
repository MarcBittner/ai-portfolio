"""Read figures the way people write them and compare them at the precision they were written with."""

import re
from dataclasses import dataclass

UNITS = {"k": 1e3, "thousand": 1e3, "m": 1e6, "mm": 1e6, "mn": 1e6, "million": 1e6, "bn": 1e9, "billion": 1e9}
FIGURE = re.compile(
    r"(?<![\w.,{])(?P<cur>[$€£] ?)?(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"(?: ?(?P<pct>%|percent\b)| ?(?P<unit>thousand|million|billion|mm|mn|bn|k|m)\b)?(?![\w]|\.\d|,\d)", re.I)


@dataclass(frozen=True)
class Figure:
    value: float
    kind: str  # money, percent or plain
    digits: int
    text: str = ""
    start: int = 0


def _digits(num: str) -> int:
    """Digits that carry meaning. 410 has two, because the zero may only fill the place; 15.0 has three."""
    plain = num.replace(",", "")
    whole = plain.replace(".", "").lstrip("0")
    return len(whole if "." in plain else whole.rstrip("0"))


def read(text: str) -> list[Figure]:
    out = []
    for m in FIGURE.finditer(text):
        num = float(m["num"].replace(",", ""))
        kind = "percent" if m["pct"] else "money" if m["cur"] else "plain"
        if kind == "plain" and not m["unit"] and re.fullmatch(r"(19|20)\d\d", m["num"]):
            continue
        out.append(Figure(num * UNITS.get((m["unit"] or "").lower(), 1), kind, _digits(m["num"]), m[0], m.start()))
    return out


def rounds_to(exact: float, seen: Figure) -> bool:
    """True when the exact figure, rounded to as many digits as were written, is the figure written. A half fits."""
    if not exact or not seen.digits:
        return False
    place = 10.0 ** (int(f"{seen.value:e}".split("e")[1]) - seen.digits + 1)
    return abs(exact - seen.value) <= place / 2 * (1 + 1e-9)


def same_kind(a: str, b: str) -> bool:
    """A dollar sign is often left out, a percent sign is not."""
    return (a == "percent") == (b == "percent")


def worked_out(facts: list[tuple[str, Figure]]) -> list[tuple[str, str, str, float]]:
    """Figures that follow from two facts: (how, input name, kind, value)."""
    out = []
    for a_name, a in facts:
        for b_name, b in facts:
            if a_name == b_name or "percent" in (a.kind, b.kind) or not b.value:
                continue
            if a.kind == b.kind:
                out.append((f"{a_name} / {b_name}", f"{slug(a_name)}_to_{slug(b_name)}", "percent",
                            100 * a.value / b.value))
                if a.value > b.value:
                    out.append((f"{a_name} / {b_name} - 1", f"{slug(a_name)}_over_{slug(b_name)}", "percent",
                                100 * (a.value / b.value - 1)))
                    out.append((f"{a_name} - {b_name}", f"{slug(a_name)}_less_{slug(b_name)}", a.kind,
                                a.value - b.value))
            elif a.kind == "money":
                out.append((f"{a_name} / {b_name}", f"{slug(a_name)}_per_{slug(b_name)}", "money", a.value / b.value))
    return out


def slug(label: str) -> str:
    return re.sub(r"\W+", "_", label.lower()).strip("_")
