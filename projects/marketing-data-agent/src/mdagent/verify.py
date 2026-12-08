"""Verification of model narration: stated numbers must come from the result, cited row keys must
exist. Anything else is dropped or the whole narration is replaced by the code-written one."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_NUM = re.compile(r"(?<![\w\[:-])-?\d[\d,]*(?:\.\d+)?")
_CITE = re.compile(r"\[row:([^\]]+)\]")


def fmt(v) -> str:
    if isinstance(v, float) and v == int(v):
        return f"{int(v):,}"
    if isinstance(v, int):
        return f"{v:,}"
    return f"{v:,.2f}"


def allowed_numbers(values: list[float]) -> set[str]:
    out = set()
    total = sum(values)
    cands = list(values) + [total, len(values)]
    if total:
        cands += [100.0 * v / total for v in values]
    for v in cands:
        out.add(fmt(round(float(v), 2)))
        out.add(fmt(round(float(v), 1)))
        out.add(fmt(round(float(v))))
    return out


@dataclass
class Checked:
    text: str
    ok: bool
    bad_numbers: list[str] = field(default_factory=list)
    dropped_ids: list[str] = field(default_factory=list)


def check_narration(text: str, keys: list[str], values: list[float],
                    fallback: str) -> Checked:
    ids = _CITE.findall(text)
    dropped = [i for i in ids if i not in keys]
    clean = _CITE.sub(lambda m: m.group(0) if m.group(1) in keys else "", text)
    ok_numbers = allowed_numbers(values)
    scan = clean
    for k in sorted(keys, key=len, reverse=True):
        scan = scan.replace(k, " ")
    bad = [n for n in _NUM.findall(scan)
           if n.replace(",", "") not in {x.replace(",", "") for x in ok_numbers}]
    if bad:
        return Checked(fallback, False, bad, dropped)
    return Checked(re.sub(r"\s+", " ", clean).strip(), True, [], dropped)
