"""Invented county permit portals, bundled so the app never touches a real site."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta
from html import escape

TODAY = date(2026, 3, 18)
TYPES = ["Roofing", "Solar", "New construction", "Electrical", "HVAC", "Demolition", "Plumbing"]
STREETS = ["Alder", "Birch", "Canyon", "Dry Creek", "Elm", "Foothill", "Granite", "Juniper", "Orchard", "Quarry"]

COUNTIES = {
    "cedar": ("Cedar Flats County", "CF", "table"),
    "harbor": ("Harbor County", "HB", "cards"),
    "mesa": ("Mesa Ridge County", "MR", "table"),
    "pine": ("Pine Hollow County", "PH", "list"),
    "lakeview": ("Lakeview County", "LV", "table"),
    "summit": ("Summit County", "SM", "cards"),
    "bluff": ("Red Bluff County", "RB", "list"),
    "orchard": ("Orchard Valley County", "OV", "table"),
}

# What changed overnight, per county. Counties not listed did not change.
OVERNIGHT = {"cedar": "renamed", "harbor": "dayfirst", "mesa": "feecolumn", "pine": "ratelimit", "lakeview": "login"}

LABELS = {"permit_no": "Permit #", "issued": "Issued", "type": "Type", "address": "Address", "valuation": "Valuation"}


@dataclass(frozen=True)
class Response:
    status: int
    body: str


def records(county: str, day: date = TODAY, n: int = 12) -> list[dict]:
    """Permits listed on `day`: a rolling window, so consecutive days overlap."""
    code = COUNTIES[county][1]
    last = (day - date(2026, 1, 1)).days
    out = []
    for i in range(last, last - n, -1):
        r = random.Random(f"{county}:{i}")
        issued = date(2026, 1, 1) + timedelta(days=i - r.randint(0, 2))
        out.append({
            "permit_no": f"{code}-26-{4000 + i}",
            "issued": issued.isoformat(),
            "type": r.choice(TYPES),
            "address": f"{r.randint(100, 9800)} {r.choice(STREETS)} Rd",
            "valuation": r.randrange(8, 640) * 500,
        })
    return out


def _fee(rec: dict) -> int:
    return 45 + rec["valuation"] // 190


def _cells(rec: dict, change: str) -> list[tuple[str, str, str]]:
    """(key, visible label, text) in display order."""
    y, m, d = rec["issued"].split("-")
    issued = f"{d}/{m}/{y}" if change == "dayfirst" else f"{m}/{d}/{y}"
    cells = [(k, LABELS[k], {"issued": issued, "valuation": f"${rec['valuation']:,}"}.get(k, str(rec[k])))
             for k in LABELS]
    if change == "feecolumn":
        cells[4] = ("fee", "Fee paid", f"${_fee(rec):,}")
        cells.append(("jobvalue", "Job value", f"${rec['valuation']:,}"))
    return cells


def render(county: str, change: str = "none", day: date = TODAY) -> str:
    name, _, layout = COUNTIES[county]
    rows = records(county, day)
    renamed = change == "renamed"

    def cls(key: str) -> str:
        key = {"fee": "valuation", "jobvalue": "jv"}.get(key, key)
        return f"x-{key[:3]}9" if renamed else f"c-{key}"

    if layout == "table":
        head = "".join(f"<th>{escape(lbl)}</th>" for _, lbl, _ in _cells(rows[0], change))
        body = "".join(
            f'<tr class="{"x-r9" if renamed else "permit"}">'
            + "".join(f'<td class="{cls(k)}" data-label="{escape(lbl)}">{escape(v)}</td>'
                      for k, lbl, v in _cells(r, change))
            + "</tr>" for r in rows)
        main = f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"
    else:
        outer, inner = ("div", "span") if layout == "cards" else ("li", "div")
        body = "".join(
            f'<{outer} class="{"x-r9" if renamed else "permit"}">'
            + "".join(f'<{inner} class="{cls(k)}" data-label="{escape(lbl)}"><small>{escape(lbl)}</small> '
                      f"<b>{escape(v)}</b></{inner}>" for k, lbl, v in _cells(r, change))
            + f"</{outer}>" for r in rows)
        main = f"<ul>{body}</ul>" if layout == "list" else f"<section>{body}</section>"
    style = ("body{font:13px system-ui;margin:10px}td,th{border:1px solid #ccc;padding:3px 6px}"
             "table{border-collapse:collapse}.permit,.x-r9{margin-bottom:6px}b{margin-right:8px;font-weight:500}")
    return (f"<!doctype html><meta charset=utf-8><title>{escape(name)} permits</title><style>{style}</style>"
            f"<h3>{escape(name)}: issued building permits (invented data)</h3>{main}")


def fetch(county: str, delay_s: float, change: str) -> Response:
    if change == "ratelimit" and delay_s < 5:
        return Response(429, "<h1>429 Too Many Requests</h1><p>Retry-After: 5</p>")
    if change == "login":
        return Response(200, "<h1>Sign in to continue</h1><form><input name=user><input type=password>"
                             "<p>Complete the CAPTCHA to prove you are human.</p></form>")
    return Response(200, render(county, change))
