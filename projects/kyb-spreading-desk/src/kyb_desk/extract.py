"""Printed statements to spread: parse lines with their page and line number, map labels, tie the totals out, compute ratios."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .chart import ACCOUNTS, HEADER_SECTIONS, TIES, map_label, norm

TOK = r"(?:\(?\$?\d[\d,]*(?:\.\d+)?\)?|—)"
ITEM = re.compile(rf"^\s*(\d+)\s{{2}}(.*?)\s{{2,}}({TOK}(?:\s+{TOK})*)\s*$")
HEAD = re.compile(r"^\s*(\d+)\s{2}(\S.*?)\s*$")
PAGE = re.compile(r"^--\s*Page\s+(\d+)")
YEARS = re.compile(r"\b(19|20)\d\d\b")
TOLERANCE = 1


@dataclass
class Line:
    no: int
    page: int
    label: str
    section: str
    values: list[int]
    text: str


@dataclass
class Doc:
    years: list[int]
    multiplier: int
    lines: list[Line]
    problems: list[str] = field(default_factory=list)
    text: str = ""


def parse_amount(tok: str) -> int:
    if tok == "—":
        return 0
    neg = tok.startswith("(") and tok.endswith(")")
    n = int(round(float(re.sub(r"[^\d.]", "", tok) or 0)))
    return -n if neg else n


def parse(text: str) -> Doc:
    years: list[int] = []
    mult = 1
    page = 1
    section = ""
    lines: list[Line] = []
    problems: list[str] = []
    for raw in text.splitlines():
        low = raw.lower()
        if "in thousands" in low:
            mult = 1000
        m = PAGE.match(raw.strip())
        if m:
            page = int(m.group(1))
            continue
        if low.startswith("fiscal year"):
            years = [int(y.group(0)) for y in re.finditer(r"\b(?:19|20)\d\d\b", raw)]
            continue
        m = ITEM.match(raw)
        if m:
            vals = [parse_amount(t) * mult for t in re.findall(TOK, m.group(3))]
            if years and len(vals) != len(years):
                problems.append(f"line {m.group(1)}: {len(vals)} amounts for {len(years)} year columns")
                continue
            lines.append(Line(int(m.group(1)), page, m.group(2).strip(), section, vals, raw.rstrip()))
            continue
        m = HEAD.match(raw)
        if m and norm(m.group(2)) in {norm(k) for k in HEADER_SECTIONS}:
            section = HEADER_SECTIONS.get(m.group(2).strip().lower().replace("'", ""), HEADER_SECTIONS.get(norm(m.group(2)), section))
    if not years:
        problems.append("no 'Fiscal years' header found")
    order = sorted(range(len(years)), key=lambda i: years[i])
    if order != list(range(len(years))):
        years = [years[i] for i in order]
        for ln in lines:
            ln.values = [ln.values[i] for i in order]
    return Doc(years, mult, lines, problems, text)


def map_lines(doc: Doc, overrides: dict[int, str] | None = None) -> list[dict]:
    overrides = overrides or {}
    out: list[dict] = []
    for pass_no in (1, 2):
        ref = 0
        if pass_no == 2:
            rev = next((o for o in out if o["account"] == "revenue"), None)
            ta = next((o for o in out if o["account"] == "total_assets"), None)
            ref = {"is": abs(rev["values"][-1]) if rev else 0, "bs": abs(ta["values"][-1]) if ta else 0}
        else:
            ref = None
        out = []
        for ln in doc.lines:
            share = 0.0
            if ref:
                base = ref["bs"] if ln.section in ("ca", "nca", "cl", "ltl", "eq") else ref["is"]
                share = max(abs(v) for v in ln.values) / base if base else 0.0
            mp = map_label(ln.label, ln.section, share)
            rec = {"no": ln.no, "page": ln.page, "label": ln.label, "section": ln.section, "values": ln.values, "account": mp.account, "method": mp.method,
                   "confidence": mp.confidence, "status": mp.status, "note": mp.note, "candidates": mp.candidates or [], "text": ln.text}
            if ln.no in overrides:
                rec.update(account=overrides[ln.no], method="analyst", confidence=1.0, status="accepted", note="set by an analyst")
            out.append(rec)
    return out


def swaps(n: int) -> list[int]:
    d = list(str(abs(n)))
    res = []
    for i in range(1, len(d)):
        if d[i] != d[i - 1]:
            e = d[:]
            e[i], e[i - 1] = e[i - 1], e[i]
            res.append(int("".join(e)) * (1 if n >= 0 else -1))
    return res


def account_values(doc: Doc, mapped: list[dict], fixes: dict[tuple[int, int], int] | None = None) -> tuple[dict[int, dict[str, int]], dict[int, dict[str, int]], dict[str, list[dict]]]:
    """Return (summed item accounts, printed totals, the lines behind each account) per year."""
    fixes = fixes or {}
    items: dict[int, dict[str, int]] = {y: {} for y in doc.years}
    printed: dict[int, dict[str, int]] = {y: {} for y in doc.years}
    parts: dict[str, list[dict]] = {}
    for m in mapped:
        acct = m["account"]
        if not acct:
            continue
        for i, y in enumerate(doc.years):
            v = fixes.get((m["no"], y), m["values"][i])
            if ACCOUNTS[acct]["total"]:
                printed[y][acct] = v
            else:
                items[y][acct] = items[y].get(acct, 0) + v
        parts.setdefault(acct, []).append(m)
    return items, printed, parts


def tie_out(doc: Doc, mapped: list[dict], fixes: dict[tuple[int, int], int] | None = None) -> list[dict]:
    fixes = fixes or {}
    items, printed, parts = account_values(doc, mapped, fixes)
    findings: list[dict] = []
    for y in doc.years:
        for total, comps in TIES.items():
            if total not in printed[y]:
                continue
            calc = 0
            for acct, sign in comps:
                v = printed[y][acct] if ACCOUNTS[acct]["total"] and acct in printed[y] else items[y].get(acct, 0)
                calc += sign * v
            diff = printed[y][total] - calc
            if abs(diff) <= TOLERANCE:
                continue
            f = {"rule": f"tie:{total}", "year": y, "printed": printed[y][total], "computed": calc, "diff": diff, "account": total, "suggestions": []}
            for acct, sign in comps:
                for m in parts.get(acct, []):
                    if ACCOUNTS[acct]["total"]:
                        continue
                    x = fixes.get((m["no"], y), m["values"][doc.years.index(y)])
                    for x2 in swaps(x):
                        if sign * (x2 - x) == diff:
                            f["suggestions"].append({"kind": "digit-swap", "line": m["no"], "year": y, "label": m["label"], "from": x, "to": x2, "why": f"swapping two digits of {x:,} gives {x2:,}, which closes the {abs(diff):,} gap"})
                    if sign * (-2 * x) == diff and x != 0:
                        f["suggestions"].append({"kind": "sign-flip", "line": m["no"], "year": y, "label": m["label"], "from": x, "to": -x, "why": f"the sign of {x:,} looks reversed"})
            if not f["suggestions"]:
                f["hint"] = f"no single digit swap or sign flip explains a gap of {abs(diff):,}; a line may be missing or an amount misread"
            findings.append(f)
        if "total_assets" in printed[y] and "total_liab_equity" in printed[y]:
            d = printed[y]["total_assets"] - printed[y]["total_liab_equity"]
            if abs(d) > TOLERANCE:
                findings.append({"rule": "balance", "year": y, "printed": printed[y]["total_assets"], "computed": printed[y]["total_liab_equity"], "diff": d, "account": "total_assets", "suggestions": [], "hint": "assets and liabilities plus equity differ"})
    seen: dict[tuple, int] = {}
    for m in mapped:
        key = (norm(m["label"]), tuple(m["values"]))
        if key in seen and any(m["values"]):
            findings.append({"rule": "duplicate", "year": doc.years[-1], "printed": m["values"][-1], "computed": 0, "diff": m["values"][-1], "account": m["account"], "suggestions": [], "hint": f"line {m['no']} repeats line {seen[key]}"})
        seen[key] = m["no"]
    return findings


def ratios(doc: Doc, mapped: list[dict], fixes: dict[tuple[int, int], int] | None = None) -> dict[int, dict]:
    items, printed, _ = account_values(doc, mapped, fixes)
    out: dict[int, dict] = {}
    prev_rev = None
    for y in doc.years:
        v = {**items[y], **printed[y]}
        rev = v.get("revenue", 0)
        if rev == 0:
            out[y] = {"revenue": 0}
            prev_rev = None
            continue
        ni = v.get("net_income", 0)
        dep, intr = v.get("depreciation", 0), v.get("interest_expense", 0)
        ebitda = v.get("operating_income", 0) + dep
        service = intr + v.get("current_ltd", 0)
        eq = v.get("total_equity", 0)
        tcl = v.get("total_current_liab", 0)
        debt = v.get("current_ltd", 0) + v.get("long_term_debt", 0)
        out[y] = {
            "revenue": rev, "growth": (rev / prev_rev - 1) if prev_rev else None, "gross_margin": v.get("gross_profit", 0) / rev, "ebitda": ebitda, "net_income": ni,
            "dscr": (ni + dep + intr) / service if service > 0 else None, "current_ratio": v.get("total_current_assets", 0) / tcl if tcl else None,
            "leverage": v.get("total_liabilities", 0) / eq if eq > 0 else None, "debt_to_ebitda": debt / ebitda if ebitda > 0 else None,
            "total_assets": v.get("total_assets", 0), "total_liabilities": v.get("total_liabilities", 0), "total_equity": eq,
            "distributions": abs(v.get("distributions", 0)),
        }
        prev_rev = rev
    return out
