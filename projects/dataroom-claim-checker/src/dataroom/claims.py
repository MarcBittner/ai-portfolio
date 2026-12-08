"""Management claims: parsed from the deck by rules, checked against computed artifacts."""

import csv
import dataclasses
import io
import re

from .artifacts import fmt
from .ingest import Room, ingest, parse_money
from .metrics import METRICS, compute_all

RULES = [
    ("arr_growth", r"\bARR grew"),
    ("arr_2025", r"\bARR (?:reached|of|at)\b"),
    ("nrr_2025", r"net revenue retention"),
    ("grr_2025", r"gross revenue retention"),
    ("logo_retention", r"logo retention"),
    ("top_customer_share", r"largest customer"),
    ("gross_margin_2025", r"gross margin"),
    ("ar_over_90_share", r"receivables"),
    ("cac_payback", r"CAC payback"),
]
UNITS = {"arr_2025": "usd", "cac_payback": "months"}
NEEDS = {"cac_payback": "customer-acquisition (sales and marketing) spend, which the room does not contain"}
GT = r"\b(above|over|more than|at least|exceeds?)\b"
LT = r"\b(under|below|less than|at most)\b"


def parse_deck(text: str) -> list[dict]:
    claims = []
    for line in (ln.strip() for ln in text.split("\n")):
        for metric, pat in RULES:
            if not re.search(pat, line, re.I):
                continue
            m = re.search(r"\$(\d+(?:\.\d+)?)\s*([MK])", line)
            if m:
                target = float(m.group(1)) * (1e6 if m.group(2) == "M" else 1e3)
            else:
                m = re.search(r"(\d+(?:\.\d+)?)\s*(%|months?)", line)
                if not m:
                    break
                target = float(m.group(1)) / (100 if m.group(2) == "%" else 1)
            lead = line[max(0, m.start() - 16):m.start()]
            cmp = "gt" if re.search(GT, lead, re.I) else "lt" if re.search(LT, lead, re.I) else "eq"
            claims.append({"id": f"c{len(claims) + 1}", "text": line, "metric": metric,
                           "cmp": cmp, "target": target, "unit": UNITS.get(metric, "pct")})
            break
    return claims


def holds(cmp: str, value: float, target: float, unit: str) -> bool:
    if cmp == "gt":
        return value > target
    if cmp == "lt":
        return value < target
    tol = 0.01 * abs(target) if unit == "usd" else 0.005
    return abs(value - target) <= tol


def quarantined_amounts(room: Room, file: str, reason_has: str) -> list[float]:
    out = []
    for q in room.reports[file].quarantined:
        if reason_has in q.reason and q.raw:
            cells = next(csv.reader(io.StringIO(q.raw)))
            v = parse_money(cells[-1])
            if v is not None:
                out.append(v)
    return out


def alternative_definitions(claim: dict, files: dict, room: Room) -> str | None:
    """Which looser definition reproduces a contradicted figure; the usual way a deck number goes wrong."""
    for field, variant, text in (("nrr_cohort", False, "churned customers are dropped from the base"),
                                 ("dedupe", False, "duplicate billing rows are counted twice")):
        if getattr(room.cfg, field) is variant:
            continue
        alt = ingest(files, dataclasses.replace(room.cfg, **{field: variant}))
        a = METRICS[claim["metric"]](alt)
        if a is not None and holds(claim["cmp"], a.value, claim["target"], claim["unit"]):
            return f"The deck figure is reproduced only if {text} ({fmt(a.value, claim['unit'])})."
    return None


def check(claims: list[dict], room: Room, files: dict) -> list[dict]:
    arts = compute_all(room)
    out = []
    for c in claims:
        r = dict(c)
        a = arts.get(c["metric"])
        if a is None:
            r.update(verdict="no_data", computed=None,
                     why=f"Cannot be checked: needs {NEEDS.get(c['metric'], 'data the room does not contain')}.")
            out.append(r)
            continue
        ok = holds(c["cmp"], a.value, c["target"], c["unit"])
        r.update(computed={"id": a.id, "value": a.value, "shown": fmt(a.value, a.unit), "unit": a.unit},
                 verdict="confirmed" if ok else "contradicted")
        r["why"] = f"Computed {fmt(a.value, a.unit)}; the deck says {fmt(c['target'], c['unit'])}."
        if c["metric"] == "ar_over_90_share" and ok and getattr(room, "ar_unreadable", None):
            total = sum(x["amount"] for x in room.ar)
            over = sum(x["amount"] for x in room.ar if x["days"] > 90)
            x = (c["target"] * total - over) / (1 - c["target"])
            r["verdict"] = "needs_review"
            r["why"] += (f" {len(room.ar_unreadable)} invoice with an unreadable amount is "
                         f"{room.ar_unreadable[0]['days']} days overdue: the claim holds unless it is above {fmt(x, 'usd')}.")
        if c["metric"] == "arr_2025" and ok:
            bound = sum(quarantined_amounts(room, "billing_export.csv", "month")) * 12
            tol = 0.01 * c["target"]
            r["why"] += (f" One row with an impossible month ({fmt(bound / 12, 'usd')}) was set aside; "
                         f"even if it belonged to December the ARR moves at most {fmt(bound, 'usd')}.")
            if bound > tol:
                r["verdict"] = "needs_review"
        if not ok and c["metric"] in ("nrr_2025", "arr_2025"):
            alt = alternative_definitions(c, files, room)
            if alt:
                r["why"] += " " + alt
        out.append(r)
    return out
