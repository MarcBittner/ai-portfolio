"""A small labelled set for the extraction step, run on demand: does the mapper auto-accept only what it gets right, and do the tie-outs catch injected faults."""

from __future__ import annotations

import re
import time

from . import extract
from .chart import ACCOUNTS, LABELS, SECTION_ACCOUNTS, map_label
from .synth import APPLICANTS, _label, render

# (label, section, expected account or None when a person must decide, share of revenue or assets)
HARD = [
    ("Net sales, net of discounts", "rev", "revenue", 0), ("Cost of goods sold, net", "opex", None, 0), ("Cost of products sold", "rev", "cogs", 0),
    ("Accounts payable, net", "cl", "payables", 0), ("Accounts receivables", "ca", "receivables", 0), ("Inventories, net", "ca", "inventory", 0),
    ("Notes receivable, net of current portion", "nca", None, 0.02), ("Notes payable, net of current portion", "ltl", "long_term_debt", 0.02),
    ("Long-term debt, current portion", "cl", "current_ltd", 0.02), ("Total long-term liabilities", "ltl", "total_liabilities", 0), ("Total current assets (restated)", "ca", "total_current_assets", 0),
    ("Other long-term assets", "nca", "other_assets", 0.01), ("Due from members", "nca", "other_assets", 0.01), ("Prepaids & deposits", "ca", "other_current_assets", 0.02),
    ("Mgmt fee to affiliate", "opex", "other_opex", 0.03), ("Guaranteed payments to partners", "opex", "payroll", 0.06), ("Credit card clearing", "cl", "other_current_liab", 0.004),
    ("Capital lease obligations", "ltl", "long_term_debt", 0.12), ("Equipment financing", "ltl", "long_term_debt", 0.003), ("Vendor payment plan", "cl", "current_ltd", 0.004),
    ("Customer deposits", "cl", "other_current_liab", 0.01), ("Deferred rent", "ltl", "other_lt_liab", 0.004), ("Software subscriptions", "opex", "other_opex", 0.01),
    ("Owner draws", "eq", "distributions", 0.05), ("Member distributions", "eq", "distributions", 0.05), ("Capital contributions", "eq", None, 0.02),
    ("Interest and finance charges", "below", None, 0.01), ("Gain on sale of equipment", "below", None, 0.01), ("Property tax", "opex", "other_opex", 0.005),
    ("Payroll taxes and benefits", "opex", "payroll", 0.04), ("Rent and occupancy costs", "opex", "rent", 0.04), ("Shareholder note", "ltl", "shareholder_loans", 0.02),
]
KNOWN_GAPS = {"Vendor payment plan"}
RATIO_ACCOUNTS = {"revenue", "cogs", "depreciation", "interest_expense", "other_income", "income_tax", "current_ltd", "long_term_debt", "shareholder_loans", "distributions", "cash", "receivables", "inventory", "payables"}


def mapping_cases() -> list[tuple[str, str, str | None, float]]:
    cases = list(HARD)
    sec_of = {a: s for s, accts in SECTION_ACCOUNTS.items() for a in accts}
    for acct, labels in LABELS.items():
        cases.append((labels[0], sec_of.get(acct, ""), acct, 0.0))
        if len(labels) > 2:
            cases.append((labels[2], sec_of.get(acct, ""), acct, 0.0))
    return cases


def run_mapping() -> dict:
    rows = []
    auto = correct = unsafe = review = over = 0
    for label, section, expected, share in mapping_cases():
        m = map_label(label, section, share)
        if m.status == "auto":
            auto += 1
            ok = m.account == expected
            harmless = (not ok) and expected not in RATIO_ACCOUNTS and m.account not in RATIO_ACCOUNTS and expected is not None
            correct += ok or harmless
            unsafe += not (ok or harmless)
            verdict = "auto, correct" if ok else "auto, wrong category but no ratio moves" if harmless else "AUTO, WRONG"
        else:
            review += 1
            over += expected is not None
            verdict = "sent to a person" + (" (could have been automatic)" if expected is not None else " (correctly)")
        rows.append({"label": label, "section": section, "expected": expected, "got": m.account, "method": m.method, "status": m.status, "verdict": verdict, "known_gap": label in KNOWN_GAPS and m.status == "auto" and m.account != expected})
    return {"total": len(rows), "auto": auto, "auto_correct": correct, "unsafe": unsafe, "review": review, "over_review": over,
            "precision": round(correct / auto, 4) if auto else 1.0, "coverage": round(auto / len(rows), 3), "unsafe_rate": round(unsafe / auto, 4) if auto else 0.0, "rows": rows}


FAULTS = ["swap", "sign", "drop", "duplicate"]
TARGETS = {"harbor-pine": ("inventory", "receivables", "payroll"), "lumen-freight": ("receivables", "cogs", "accrued"), "redwood-auto": ("inventory", "payables", "revenue")}


def mutate(text: str, label: str, kind: str) -> tuple[str, int | None, int | None]:
    """Edit the 2025 amount of the line with this label. Returns the text, the line number and the original value."""
    out, line_no, orig = [], None, None
    for ln in text.splitlines():
        m = re.match(r"^\s*(\d+)\s{2}" + re.escape(label) + r"\s{2,}(\S+)", ln)
        if not m or line_no is not None:
            out.append(ln)
            continue
        line_no, tok = int(m.group(1)), m.group(2)
        orig = extract.parse_amount(tok)
        if kind == "swap":
            for e in extract.swaps(orig):
                ln = ln.replace(tok, f"{e:,}", 1)
                break
        elif kind == "sign":
            ln = ln.replace(tok, f"({tok})", 1)
        elif kind == "drop":
            continue
        elif kind == "duplicate":
            out.append(ln)
        out.append(ln)
    return "\n".join(out) + "\n", line_no, orig


def run_tieout() -> dict:
    rows = []
    for a in APPLICANTS:
        if a["id"] not in TARGETS:
            continue
        clean, _ = render(a["spec"])
        for acct in TARGETS[a["id"]]:
            label = _label(acct, a["spec"].style)
            for kind in FAULTS:
                if kind == "duplicate" and acct != TARGETS[a["id"]][0]:
                    continue
                text, line_no, orig = mutate(clean, label, kind)
                doc = extract.parse(text)
                mapped = extract.map_lines(doc)
                finds = extract.tie_out(doc, mapped)
                detected = bool(finds)
                fixed = any(s["line"] == line_no and s["to"] == orig for f in finds for s in f["suggestions"]) if kind in ("swap", "sign") else None
                rows.append({"company": a["name"], "fault": kind, "line": label, "detected": detected, "fix_found": fixed})
    n = len(rows)
    det = sum(r["detected"] for r in rows)
    fixable = [r for r in rows if r["fix_found"] is not None]
    clean_false = 0
    for a in APPLICANTS:
        if a["id"] in ("harbor-pine", "northgate-dental", "lumen-freight", "quill-ledger"):
            t, _ = render(a["spec"])
            d = extract.parse(t)
            clean_false += len(extract.tie_out(d, extract.map_lines(d)))
    return {"cases": n, "detected": det, "detection_rate": round(det / n, 3) if n else 1.0, "fixable": len(fixable), "fixed": sum(1 for r in fixable if r["fix_found"]), "false_alarms_on_clean": clean_false, "rows": rows}


def run_all() -> dict:
    t0 = time.perf_counter()
    mp, to = run_mapping(), run_tieout()
    gate = {"unsafe_rate_max": 0.03, "detection_min": 0.95, "false_alarms_max": 0}
    ok = mp["unsafe_rate"] <= gate["unsafe_rate_max"] and to["detection_rate"] >= gate["detection_min"] and to["false_alarms_on_clean"] <= gate["false_alarms_max"]
    return {"mapping": mp, "tieout": to, "gate": {**gate, "pass": ok}, "ms": round((time.perf_counter() - t0) * 1000, 1), "accounts": len(ACCOUNTS)}
