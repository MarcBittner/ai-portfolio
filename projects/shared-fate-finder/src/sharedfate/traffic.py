"""Requests per minute for each path, from a CSV the visitor may add."""

import csv
import io
import re

from .scan.report import RouteInfo

ASSUMED = 60.0


def _pattern(path: str) -> re.Pattern:
    parts = re.split(r"\{[^}]*\}", path.rstrip("/") or "/")
    return re.compile("[^/]+".join(map(re.escape, parts)) + "/?")


def _shape(path: str) -> str:
    return re.sub(r"\{[^}]*\}", "{}", path.rstrip("/") or "/")


def read_traffic(text: str, routes: list[RouteInfo]) -> tuple[dict[str, float], list[str], bool]:
    """(requests per minute by route, lines that fit no route, whether the numbers are assumed)."""
    if not text.strip():
        return {r.name: ASSUMED for r in routes}, [], True
    rates = {r.name: 0.0 for r in routes}
    patterns = [(r, _pattern(r.path)) for r in sorted(routes, key=lambda r: r.path.count("{"))]
    ignored: list[str] = []
    for number, row in enumerate(csv.reader(io.StringIO(text)), 1):
        cells = [c.strip() for c in row if c.strip()]
        if not cells:
            continue
        path = next((c for c in cells if "/" in c), None)
        rate = next((c for c in reversed(cells) if re.fullmatch(r"\d+(\.\d+)?", c)), None)
        if path is None or rate is None:
            if number > 1:
                ignored.append(",".join(cells)[:120])
            continue
        method, _, rest = path.rpartition(" ")
        method = (method or next((c for c in cells if c.isalpha() and c.isupper()), "")).upper()
        rest = rest.split("?")[0]
        same = [r for r in routes if _shape(r.path) == _shape(rest) and method in ("", r.method)]
        if not same:
            same = [r for r, p in patterns if p.fullmatch(rest) and method in ("", r.method)][:1]
        if not same:
            ignored.append(",".join(cells)[:120])
        for route in same:
            rates[route.name] += float(rate) / len(same)
    return rates, ignored, False
