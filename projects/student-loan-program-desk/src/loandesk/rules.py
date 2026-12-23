"""Program rules with no database access.

Protected characteristics (age, sex, race, marital status and the rest of 12 CFR 1002.2(z)) are not
inputs: decide() reads only the keys named in FACT_KEYS.
"""

from __future__ import annotations

from datetime import date, timedelta

FACT_KEYS = ("state", "enrollment", "cost_of_attendance", "other_aid", "requested", "credit_score",
             "cosigner_score", "debt_to_income")
REVIEW_BAND = 20
MAX_REASONS = 4  # Regulation B commentary 9(b)(2): more than four is unlikely to help the applicant.


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def decide(facts: dict, settings: dict) -> dict:
    f = {k: facts.get(k) for k in FACT_KEYS}
    checks: list[dict] = []

    def check(rule: str, result: str, detail: str, reason: str = "") -> None:
        checks.append({"rule": rule, "result": result, "detail": detail, "reason": reason})

    licensed = f["state"] in settings["states"]
    check("State licensing", "pass" if licensed else "fail",
          f"Applicant lives in {f['state']}; program lends in {', '.join(settings['states'])}",
          "The program is not offered in your state of residence")
    enrolled = {"half_time_or_more": "pass", "unverified": "review"}.get(f["enrollment"], "fail")
    check("Enrollment", enrolled, "Enrollment " + str(f["enrollment"]).replace("_", " "),
          "Enrollment below half time")
    score = max(f["credit_score"] or 0, f["cosigner_score"] or 0)
    floor = settings["min_score"]
    result = "fail" if score < floor else "review" if score < floor + REVIEW_BAND else "pass"
    check("Credit score", result, f"Best score on file {score}; program minimum {floor}",
          "Credit score below the program minimum")
    dti, cap = f["debt_to_income"], settings["max_dti"]
    check("Debt to income", "pass" if dti <= cap else "fail", f"{dti}% against a {cap}% maximum",
          "Debt obligations too high for income")

    certified = max(f["cost_of_attendance"] - f["other_aid"], 0)
    amount = min(f["requested"], certified, settings["annual_limit"])
    if certified <= 0:
        check("Certified need", "fail", "Other aid already covers the cost of attendance",
              "Other financial aid already covers the cost of attendance")
    else:
        check("Amount", "pass" if amount == f["requested"] else "reduce",
              f"Asked {money(f['requested'])}; cost less other aid {money(certified)}; "
              f"annual limit {money(settings['annual_limit'])}")

    failed = [c["reason"] for c in checks if c["result"] == "fail"]
    if failed:
        outcome, amount = "declined", 0
    elif any(c["result"] == "review" for c in checks):
        outcome = "review"
    else:
        outcome = "approved"
    return {"outcome": outcome, "amount": amount, "reasons": failed[:MAX_REASONS],
            "checks": [{k: c[k] for k in ("rule", "result", "detail")} for c in checks]}


def annuity(principal: int, rate_bps: int, months: int) -> int:
    r = rate_bps / 120000
    if r == 0:
        return -(-principal // months)
    return round(principal * r / (1 - (1 + r) ** -months))


def disclosure(amount: int, settings: dict) -> dict:
    """Truth in Lending figures for one disbursement with interest-only deferral capitalised at repayment."""
    fee = round(amount * settings["fee_bps"] / 10000)
    financed = amount - fee
    deferral, months = settings["deferral_months"], settings["term_months"]
    deferred = round(amount * settings["rate_bps"] / 120000 * deferral)
    payment = annuity(amount + deferred, settings["rate_bps"], months)
    total = payment * months

    # Actuarial method (12 CFR 1026 Appendix J): the monthly rate that discounts the payments to the amount financed.
    low, high = 0.0, 0.1
    for _ in range(100):
        mid = (low + high) / 2
        pv = sum(payment / (1 + mid) ** (deferral + k) for k in range(1, months + 1))
        low, high = (mid, high) if pv > financed else (low, mid)
    return {"loan_amount": amount, "origination_fee": fee, "amount_financed": financed,
            "interest_rate": settings["rate_bps"] / 100, "apr": round(low * 1200, 3),
            "monthly_payment": payment, "payments": months, "deferral_months": deferral,
            "deferred_interest": deferred, "total_of_payments": total, "finance_charge": total - financed}


def add_business_days(start: date, days: int) -> date:
    """Days the lender is open: the general definition of business day, 12 CFR 1026.2(a)(6)."""
    holidays = {date(2026, 12, 25), date(2027, 1, 1), date(2027, 1, 18), date(2027, 2, 15)}
    d = start
    while days:
        d += timedelta(days=1)
        if d.weekday() < 5 and d not in holidays:
            days -= 1
    return d


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    return date(d.year + y, m + 1, min(d.day, 28))


def replay(principal: int, rate_bps: int, installment: int, first_due: date, entries: list[dict],
           as_of: date, deferred: int = 0) -> dict:
    """Rebuild a loan from its ledger. Payments go to interest first, then principal."""
    interest = paid_principal = capitalized = 0
    owed: list[list] = []  # [due date, cents still owed], oldest first
    skip = 0
    pending = sorted(entries, key=lambda e: e["on"])
    lines: list[dict] = []
    due = first_due
    index = 0

    def apply(entry: dict) -> None:
        nonlocal principal, interest, paid_principal, skip
        if entry["kind"] == "forbearance":
            owed.clear()
            skip = 3
            lines.append({"on": entry["on"], "what": "Hardship forbearance, 3 months", "amount": 0,
                          "to_interest": 0, "to_principal": 0})
            return
        cash = entry["amount_cents"]
        to_interest = min(cash, interest)
        interest -= to_interest
        to_principal = min(cash - to_interest, principal)
        principal -= to_principal
        paid_principal += to_principal
        left = cash
        while owed and left:
            take = min(left, owed[0][1])
            owed[0][1] -= take
            left -= take
            if not owed[0][1]:
                owed.pop(0)
        lines.append({"on": entry["on"], "what": "Payment " + entry["reference"], "amount": cash,
                      "to_interest": to_interest, "to_principal": to_principal})

    if first_due <= as_of:
        capitalized = deferred
        principal += deferred
    while due <= as_of:
        while index < len(pending) and pending[index]["on"] < due:
            apply(pending[index])
            index += 1
        interest += round(principal * rate_bps / 120000)
        if skip:
            skip -= 1
        elif principal or interest:
            owed.append([due, min(installment, principal + interest)])
        due = add_months(due, 1)
    for entry in pending[index:]:
        apply(entry)

    past = [o for o in owed if o[0] < as_of]
    days = (as_of - past[0][0]).days if past else 0
    bucket = "90+" if days >= 90 else "60-89" if days >= 60 else "30-59" if days >= 30 else \
        "1-29" if days else "current"
    return {"principal": principal, "interest": interest, "principal_repaid": paid_principal,
            "capitalized": capitalized,
            "past_due": sum(o[1] for o in past), "days_past_due": days, "bucket": bucket, "lines": lines}
