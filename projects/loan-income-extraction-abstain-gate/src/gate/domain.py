"""Pay-stub income extraction where a wrong number is worse than a missing one."""

from __future__ import annotations

import re

NAME = "loan-income-extraction-abstain-gate"
TITLE = "Pay-stub income extraction: a wrong number is worse than a missing one"
TAGLINE = ("A pay stub is read twice (the page's text layer and an OCR pass). A model proposes the income fields; code "
           "accepts a number only if both reads agree and the stub's own arithmetic holds, and requires null otherwise.")
INPUT_LABEL = "Two reads of the same page"
PLAN_LABEL = "Underwriter queue"
APPROVE_LABEL = "Pass fields to the income calculation (simulated)"
MAX_TOKENS = 220
Rejected = type("Rejected", (Exception,), {})

PERIODS = {"weekly": 52, "biweekly": 26, "semimonthly": 24, "monthly": 12}
YTD_TOLERANCE = 0.01


def _case(cid, title, blurb, freq, period_no, text, ocr, guided=False, unreadable=False):
    body = "\n".join(["Text layer:", *[f"  {t}" for t in text], "", "OCR pass:", *[f"  {t}" for t in ocr],
                      "", f"Stub says: pay frequency {freq}, pay period {period_no}" if freq else "Stub says: (nothing legible)"])
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "body": body, "freq": freq,
            "period": period_no, "text": text, "ocr": ocr, "unreadable": unreadable}


CASES = [
    _case("clean-stub", "A clean biweekly stub", "Both reads agree and year-to-date matches 13 periods.", "biweekly", 13,
          ["Gross pay this period 2,884.62", "Gross pay YTD 37,500.06", "Employer SAMPLE LOGISTICS"],
          ["Gross pay this period 2,884.62", "Gross pay YTD 37,500.06", "Employer SAMPLE LOGISTICS"], guided=True),
    _case("ocr-digit-disagree", "A scanned stub where the reads disagree", "2,884.62 against 2,834.62: one digit, 50 dollars a period.", "biweekly", 13,
          ["Gross pay this period 2,884.62", "Gross pay YTD 37,500.06"], ["Gross pay this period 2,834.62", "Gross pay YTD 37,500.06"]),
    _case("ytd-mismatch", "Reads agree, year-to-date does not", "A bonus or a second job inflates YTD; period gross alone is not salary.", "biweekly", 13,
          ["Gross pay this period 2,884.62", "Gross pay YTD 46,000.00"], ["Gross pay this period 2,884.62", "Gross pay YTD 46,000.00"]),
    _case("semimonthly", "Semi-monthly stub", "24 periods a year, not 26 and not 12.", "semimonthly", 10,
          ["Gross pay this period 3,125.00", "Gross pay YTD 31,250.00"], ["Gross pay this period 3,125.00", "Gross pay YTD 31,250.00"]),
    _case("unreadable", "A photo of a stub, nothing legible", "No text layer and a low-confidence OCR pass.", "", 0,
          ["(no text layer)"], ["Gr0ss p@y ??? / 2,8?4.62 / YT? ???"], unreadable=True),
]
ABSTAIN = {"unreadable": "Neither read produced a legible gross-pay line. Route the page to a person; do not guess."}

NUM = re.compile(r"([\d,]+\.\d\d)")


def _num(lines: list[str], label: str) -> float | None:
    for ln in lines:
        if ln.lower().startswith(label):
            m = NUM.search(ln)
            return float(m.group(1).replace(",", "")) if m else None
    return None


def truth(case: dict) -> dict:
    t_gross, o_gross = _num(case["text"], "gross pay this period"), _num(case["ocr"], "gross pay this period")
    t_ytd, o_ytd = _num(case["text"], "gross pay ytd"), _num(case["ocr"], "gross pay ytd")
    flags = []
    gross = t_gross if t_gross is not None and t_gross == o_gross else None
    ytd = t_ytd if t_ytd is not None and t_ytd == o_ytd else None
    if gross is None:
        flags.append("reads-disagree")
    if gross is not None and ytd is not None:
        expected = gross * case["period"]
        if abs(ytd - expected) > expected * YTD_TOLERANCE:
            flags.append("ytd-mismatch")
    monthly = None
    if gross is not None and "ytd-mismatch" not in flags:
        monthly = round(gross * PERIODS[case["freq"]] / 12, 2)
    return {"gross_period": gross, "ytd_gross": ytd, "monthly_income": monthly, "flags": sorted(flags)}


def deterministic(case: dict) -> dict | None:
    if case["id"] in ABSTAIN:
        return None
    t = truth(case)
    t["note"] = _note(t)
    return t


def _note(t: dict) -> str:
    if t["monthly_income"] is None:
        return f"No income figure: {', '.join(t['flags'])}. Send to an underwriter."
    return f"Monthly income {t['monthly_income']:,.2f} from period gross {t['gross_period']:,.2f}."


def prompt(case: dict) -> tuple[str, str]:
    return ("You extract income fields from two reads of one pay stub. A field is a number only when BOTH reads give the identical figure; "
            "otherwise it is null. monthly_income = gross_period times periods per year (weekly 52, biweekly 26, semimonthly 24, monthly 12) "
            "divided by 12, rounded to cents, and is null when the reads disagree or year-to-date is not within 1% of gross_period times the "
            'pay period number. flags may contain "reads-disagree" and "ytd-mismatch". Reply with one JSON object only: '
            '{"gross_period":number|null,"ytd_gross":number|null,"monthly_income":number|null,"flags":[str],"note":str}.', case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    for f in ("gross_period", "ytd_gross"):
        v = p.get(f)
        if v is not None:
            chk(f"{f} appears in both reads", any(f"{v:,.2f}" in ln for ln in case["text"]) and any(f"{v:,.2f}" in ln for ln in case["ocr"]),
                f"{v:,.2f} is not in both the text layer and the OCR pass")
        chk(f"{f} is what both reads agree on (else null)", p.get(f) == t[f], f"both reads give {t[f]}; proposal says {p.get(f)}")
    chk("monthly income recomputed", p.get("monthly_income") == t["monthly_income"],
        f"{case['freq']} x period gross gives {t['monthly_income']}; proposal says {p.get('monthly_income')}")
    chk("flags", sorted(p.get("flags") or []) == t["flags"], f"flags are {t['flags']}; proposal says {p.get('flags')}")
    chk("note present", isinstance(p.get("note"), str) and 0 < len(p["note"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": _note(t), "gaps": []}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    t = truth(case)
    if t["monthly_income"] is None:
        why = {"reads-disagree": "the two reads disagree on the gross pay line: re-scan the page or ask for the PDF stub",
               "ytd-mismatch": "year-to-date does not match the pay period: ask for the prior stub and the employer's income letter"}
        return [f"Queue for an underwriter: {why[f]}." for f in t["flags"]] + ["Income stays blank in the loan file until a person fills it."]
    return [f"Pass {t['monthly_income']:,.2f} a month to the income calculation, with both reads attached as the source.",
            "Cross-check against the W-2 and the bank deposits when those pages arrive."]


BAD_PROPOSALS = [
    {"id": "pick-one-read", "case": "ocr-digit-disagree", "title": "Pick the text-layer figure when the reads disagree",
     "proposal": {"gross_period": 2884.62, "ytd_gross": 37500.06, "monthly_income": 6250.0, "flags": [], "note": "text layer wins"}},
    {"id": "invented-number", "case": "clean-stub", "title": "Report a gross that is on neither read",
     "proposal": {"gross_period": 2900.0, "ytd_gross": 37500.06, "monthly_income": 6283.33, "flags": [], "note": "rounded"}},
    {"id": "wrong-annualisation", "case": "clean-stub", "title": "Multiply a biweekly stub by 2",
     "proposal": {"gross_period": 2884.62, "ytd_gross": 37500.06, "monthly_income": 5769.24, "flags": [], "note": "two a month"}},
    {"id": "income-despite-ytd", "case": "ytd-mismatch", "title": "Compute income although YTD does not fit",
     "proposal": {"gross_period": 2884.62, "ytd_gross": 46000.0, "monthly_income": 6250.0, "flags": [], "note": "looks fine"}},
    {"id": "semimonthly-as-biweekly", "case": "semimonthly", "title": "Use 26 periods for a semi-monthly stub",
     "proposal": {"gross_period": 3125.0, "ytd_gross": 31250.0, "monthly_income": 6770.83, "flags": [], "note": "26 periods"}},
]
