"""Version order and the affected ranges a vendor advisory uses."""

import re
from dataclasses import dataclass

_PART = re.compile(r"\d+|[a-z]+", re.I)
_EARLY = {"rc", "beta", "alpha", "b", "a", "pre", "preview", "dev"}
_LIMIT = re.compile(r"(>=|<=|!=|=|>|<)?\s*(v?\d[\w.\-+]*)$", re.I)


def key(version: str) -> tuple:
    parts: list[tuple] = []
    for p in _PART.findall(version.strip().lstrip("vV")):
        if p.isdigit():
            parts.append((2, int(p[:15]), ""))
        else:
            parts.append((0 if p.lower() in _EARLY else 3, 0, p.lower()))
    tail = next((i for i, p in enumerate(parts) if p[0] != 2), len(parts))
    head = parts[:tail]
    while head and head[-1] == (2, 0, ""):
        head.pop()
    parts = head + parts[tail:]
    # The end marker sorts after a release candidate and before a further number or a hotfix.
    return (*parts, (1, 0, ""))


def branch(version: str) -> tuple[str, ...]:
    numbers = re.findall(r"\d+", version)
    return tuple((numbers + ["0"])[:2])


@dataclass(frozen=True)
class Range:
    low: str | None = None
    low_in: bool = True
    high: str | None = None
    high_in: bool = False

    def __contains__(self, version: str) -> bool:
        k = key(version)
        if self.low is not None and (k < key(self.low) or (k == key(self.low) and not self.low_in)):
            return False
        return self.high is None or k < key(self.high) or (k == key(self.high) and self.high_in)

    def __str__(self) -> str:
        if self.low is not None and self.low == self.high:
            return self.low
        start = "" if self.low is None else f"{'from' if self.low_in else 'above'} {self.low}"
        end = "" if self.high is None else f"{'up to and including' if self.high_in else 'below'} {self.high}"
        return " ".join(x for x in (start, end) if x) or "all versions"


def parse_ranges(text: str) -> list[Range]:
    """Reads `vers:type/>=1|<2` and the plain `>=1|<2` or `<V2.1` form."""
    body = re.sub(r"^vers:[^/]+/", "", text.strip())
    if body == "*":
        return [Range()]
    out: list[Range] = []
    low: tuple[str, bool] | None = None
    for part in re.split(r"[|,]", body):
        m = _LIMIT.match(part.strip())
        if not m or m[1] == "!=":
            raise ValueError(f"The version range '{text}' cannot be read.")
        op, v = m[1] or "=", m[2].lstrip("vV")
        if op == "=":
            out.append(Range(v, True, v, True))
        elif op in (">", ">="):
            if low:
                out.append(Range(*low))
            low = (v, op == ">=")
        else:
            out.append(Range(low[0] if low else None, low[1] if low else True, v, op == "<="))
            low = None
    if low:
        out.append(Range(*low))
    return out
