"""Reads the documents, compares them with the application and does the deal math. No model here."""

from __future__ import annotations

import re
from datetime import date

from dealjacket import guides

DOCS = {"paystub": "Pay stub", "license": "Driver license", "utility": "Utility bill", "bureau": "Credit file summary"}
PER_YEAR = {"weekly": 52, "biweekly": 26, "semimonthly": 24, "monthly": 12}
NEEDED = {
    "paystub": ("employee", "employer", "pay frequency", "pay periods to date", "gross pay this period",
                "deductions", "net pay", "year-to-date gross"),
    "license": ("name", "date of birth", "address", "expires"),
    "utility": ("name", "service address", "statement date"),
    "bureau": ("name", "date of birth", "ssn ends", "address on file", "file opened", "ssn first reported",
               "open accounts", "authorized user accounts", "monthly debt payments", "fraud alert"),
}
NUMERIC = {"pay periods to date", "gross pay this period", "deductions", "net pay", "year-to-date gross",
           "open accounts", "authorized user accounts", "monthly debt payments"}
DATES = {"date of birth", "expires", "statement date"}
MONTHS = {"file opened", "ssn first reported"}


def _parse(label: str, raw: str):
    if label in NUMERIC:
        n = raw.replace("$", "").replace(",", "")
        return float(n) if re.fullmatch(r"\d{1,9}(\.\d{1,2})?", n) else None
    try:
        if label in DATES:
            return date.fromisoformat(raw)
        if label in MONTHS:
            return date.fromisoformat(raw + "-01")
    except ValueError:
        return None
    if label == "pay frequency":
        return raw.lower() if raw.lower() in PER_YEAR else None
    return raw or None


def read(docs: dict) -> tuple[list[dict], dict]:
    """A field is kept only when exactly one readable line states it."""
    fields, values = [], {}
    for doc, labels in NEEDED.items():
        lines = [ln.strip() for ln in docs.get(doc, "").splitlines()]
        for label in labels:
            hits = [ln for ln in lines if ln.lower().startswith(label + ":")]
            parsed = [_parse(label, ln.split(":", 1)[1].strip()) for ln in hits]
            if not hits:
                problem = "no line states it"
            elif len({str(p) for p in parsed}) > 1:
                problem = "two lines disagree"
            elif parsed[0] is None:
                problem = "the value cannot be read"
            else:
                problem = ""
            if not problem:
                values[(doc, label)] = parsed[0]
            fields.append({"doc": DOCS[doc], "name": label, "line": " | ".join(hits), "problem": problem})
    return fields, values


def _norm(s: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9#]+", " ", str(s).lower()).split())


def payment(principal: float, apr: float, months: int) -> float:
    r = apr / 1200
    return principal / months if r == 0 else principal * r / (1 - (1 + r) ** -months)


def _months_between(a: date, b: date) -> int:
    return (b.year - a.year) * 12 + b.month - a.month


def check(app: dict, docs: dict, as_of: str) -> dict:
    today = date.fromisoformat(as_of)
    fields, v = read(docs)
    findings: list[dict] = []

    def add(rid, level, title, detail, ask, topic, evidence=()):
        findings.append({"id": rid, "level": level, "title": title, "detail": detail, "ask": ask,
                         "evidence": [e for e in evidence if e], "guide": guides.search(topic, 1)})

    def line(doc, label):
        return next((f"{f['doc']}: {f['line']}" for f in fields
                     if f["doc"] == DOCS[doc] and f["name"] == label and f["line"]), "")

    unread = [f for f in fields if f["problem"]]
    if unread:
        add("unread", "ask", f"{len(unread)} field(s) could not be read",
            "; ".join(f"{f['doc']}, {f['name']}: {f['problem']}" for f in unread[:6]),
            "A clear copy of the document", "document proof verify copy pay stub license")

    for doc, label in (("paystub", "employee"), ("license", "name"), ("utility", "name"), ("bureau", "name")):
        got = v.get((doc, label))
        if got and _norm(got) != _norm(app["name"]):
            add(f"name-{doc}", "ask", f"Name on the {DOCS[doc].lower()} differs",
                f"Application: {app['name']}. Document: {got}.", f"A {DOCS[doc].lower()} in the applicant's name",
                "name must match the application driver license", [line(doc, label)])
    for doc in ("license", "bureau"):
        got = v.get((doc, "date of birth"))
        if got and got.isoformat() != app["dob"]:
            add(f"dob-{doc}", "stop", f"Date of birth on the {DOCS[doc].lower()} differs",
                f"Application: {app['dob']}. Document: {got}.", "Identity verified in person",
                "date of birth must match the application driver license", [line(doc, "date of birth")])
    got = v.get(("bureau", "ssn ends"))
    if got and got != app["ssn_last4"]:
        add("ssn", "stop", "Social Security number does not match the credit file",
            f"Application ends {app['ssn_last4']}, credit file ends {got}.", "Identity verified in person",
            "identity red flags verified in person", [line("bureau", "ssn ends")])

    off = [(d, label) for d, label in (("license", "address"), ("utility", "service address"),
                                       ("bureau", "address on file"))
           if v.get((d, label)) and _norm(v[(d, label)]) != _norm(app["address"])]
    if off:
        add("address", "ask", "Addresses do not match",
            f"Application: {app['address']}. Differs on: {', '.join(DOCS[d].lower() for d, _ in off)}.",
            "Proof of residence at the application address", "address license utility bill match residence",
            [line(d, label) for d, label in off])
    billed = v.get(("utility", "statement date"))
    if billed and (today - billed).days > 60:
        add("old-bill", "ask", "Utility bill is too old", f"Dated {billed}, {(today - billed).days} days before {as_of}.",
            "A utility bill from the last 60 days", "utility bill older than 60 days residence",
            [line("utility", "statement date")])
    expires = v.get(("license", "expires"))
    if expires and expires < today:
        add("license-expired", "ask", "Driver license has expired", f"Expired {expires}.",
            "A current driver license", "driver license unexpired contract date", [line("license", "expires")])

    signs, evidence = [], []
    opened = v.get(("bureau", "file opened"))
    file_months = _months_between(opened, today) if opened else None
    age = today.year - date.fromisoformat(app["dob"]).year
    if file_months is not None and age >= 30 and file_months < 24:
        signs.append(f"a {age}-year-old with a {file_months}-month credit file")
        evidence.append(line("bureau", "file opened"))
    total, au = v.get(("bureau", "open accounts")), v.get(("bureau", "authorized user accounts"))
    if total and au is not None and au / total >= 0.5:
        signs.append(f"{au:.0f} of {total:.0f} accounts are authorized user accounts")
        evidence.append(line("bureau", "authorized user accounts"))
    if re.search(r"#\s*\d+", app["address"]) and re.search(r"commerce|plaza|mail|box", app["address"], re.I):
        signs.append("the address looks like a mailbox at a business")
    alert = v.get(("bureau", "fraud alert"))
    if alert and _norm(alert) != "none":
        signs.append(f"fraud alert on file: {alert}")
        evidence.append(line("bureau", "fraud alert"))
    if signs:
        strong = len(signs) >= 2 or (alert and _norm(alert) != "none")
        add("identity", "stop" if strong else "ask", "Identity red flags", "; ".join(signs).capitalize() + ".",
            "Identity verified in person", "young credit file authorized user mailbox address fraud alert identity",
            evidence)

    stated = float(app["monthly_income"])
    gross, freq = v.get(("paystub", "gross pay this period")), v.get(("paystub", "pay frequency"))
    proven = round(gross * PER_YEAR[freq] / 12, 2) if gross and freq else None
    employer = v.get(("paystub", "employer"))
    if employer and _norm(employer) != _norm(app["employer"]):
        add("employer", "ask", "Employer differs", f"Application: {app['employer']}. Pay stub: {employer}.",
            "Employment verification", "verify employment and pay", [line("paystub", "employer")])
    if proven is not None and stated > proven * 1.10:
        add("income", "ask", "Stated income is above the pay stub",
            f"Application: ${stated:,.0f} a month. Pay stub works out to ${proven:,.0f}. The math below uses the pay stub.",
            "Second recent pay stub or bank statements", "stated income above pay stub proof of income",
            [line("paystub", "gross pay this period"), line("paystub", "pay frequency")])
    wrong = []
    ded, net = v.get(("paystub", "deductions")), v.get(("paystub", "net pay"))
    if gross is not None and ded is not None and net is not None and abs(gross - ded - net) > 1:
        wrong.append(f"{gross:,.2f} minus {ded:,.2f} is {gross - ded:,.2f}, net pay says {net:,.2f}")
    periods, ytd = v.get(("paystub", "pay periods to date")), v.get(("paystub", "year-to-date gross"))
    if gross and periods and ytd is not None and abs(ytd - gross * periods) > gross:
        wrong.append(f"{periods:.0f} periods of {gross:,.2f} is {gross * periods:,.2f}, year-to-date says {ytd:,.2f}")
    if wrong:
        add("stub-math", "ask", "Pay stub does not add up", "; ".join(wrong) + ".",
            "Employment and pay verified with the employer", "pay stub gross deductions net year-to-date do not add up",
            [line("paystub", x) for x in ("gross pay this period", "deductions", "net pay", "year-to-date gross")])

    income = min(stated, proven) if proven is not None else stated
    financed = max(app["price"] + app["fees"] - app["down"], 0.0)
    pay = payment(financed, app["apr"], app["term_months"])
    debts = v.get(("bureau", "monthly debt payments"))
    pti = pay / income
    dti = None if debts is None else (pay + debts + app["monthly_housing"]) / income
    ltv = financed / app["book_value"]
    lenders = []
    for key, p in guides.LENDERS.items():
        misses = []
        if pti > p["pti"]:
            misses.append((f"{key}-pti", f"payment is {pti:.1%} of income, limit {p['pti']:.0%}"))
        if dti is None:
            misses.append((f"{key}-dti", "debt payments are unknown"))
        elif dti > p["dti"]:
            misses.append((f"{key}-dti", f"total debt is {dti:.1%} of income, limit {p['dti']:.0%}"))
        if ltv > p["ltv"]:
            misses.append((f"{key}-ltv", f"loan is {ltv:.1%} of book value, limit {p['ltv']:.0%}"))
        if file_months is None or file_months < p["file_months"]:
            misses.append((f"{key}-file", f"credit file must be {p['file_months']} months old"))
        if income < p["income"]:
            misses.append((f"{key}-file", f"income floor is ${p['income']:,}"))
        lenders.append({"key": key, "name": p["name"], "fits": not misses,
                        "misses": [{"passage": i, "text": t} for i, t in misses]})

    rank = {"stop": 0, "ask": 1}
    findings.sort(key=lambda f: rank[f["level"]])
    return {"fields": fields, "findings": findings,
            "math": {"income_used": round(income, 2), "income_from_stub": proven, "financed": round(financed, 2),
                     "payment": round(pay, 2), "pti": round(pti, 4), "dti": None if dti is None else round(dti, 4),
                     "ltv": round(ltv, 4)},
            "lenders": lenders,
            **verdict(findings, lenders)}


def verdict(findings: list[dict], lenders: list[dict]) -> dict:
    stips = list(dict.fromkeys(f["ask"] for f in findings))
    if any(f["level"] == "stop" for f in findings):
        return {"outcome": "stop", "headline": "Stop: verify identity before this goes to any lender", "stips": stips}
    if findings:
        return {"outcome": "ask", "headline": "Hold: collect these before sending", "stips": stips}
    if not any(x["fits"] for x in lenders):
        return {"outcome": "restructure", "headline": "Documents agree, but no lender program fits this structure",
                "stips": []}
    return {"outcome": "ready", "headline": "Ready to send to a lender", "stips": []}
