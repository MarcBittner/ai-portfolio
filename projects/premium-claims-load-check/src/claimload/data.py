"""Invented monthly files from a program administrator, with the faults planted on purpose."""

import csv
import io
import random
from datetime import date, timedelta

MONTHS = ["2026-09", "2026-10", "2026-11"]
PROGRAMS = {"CA": "Commercial auto", "XL": "Excess liability", "CE": "Contractors equipment"}
STATES = ["AL", "GA", "TN", "TX", "FL"]
PREMIUM_FIELDS = ["policy_number", "program_code", "state", "effective_date", "expiry_date", "written_premium"]
CLAIM_FIELDS = ["claim_number", "policy_number", "loss_date", "paid_amount", "case_reserve"]


def month_end(month: str) -> date:
    y, m = int(month[:4]), int(month[5:])
    return date(y + m // 12, m % 12 + 1, 1) - timedelta(days=1)


def _policies(month: str, rng: random.Random) -> list[dict]:
    rows = []
    base = {"CA": 8200, "XL": 15500, "CE": 3900}
    for i in range(1, 37):
        code = list(PROGRAMS)[i % 3]
        eff = date.fromisoformat(f"{month}-01") + timedelta(days=rng.randrange(0, 20))
        rows.append(
            {
                "policy_number": f"{code}-{month[2:4]}{month[5:]}-{i:03d}",
                "program_code": code,
                "state": rng.choice(STATES),
                "effective_date": eff.isoformat(),
                "expiry_date": (eff.replace(year=eff.year + 1) - timedelta(days=1)).isoformat(),
                "written_premium": f"{base[code] * rng.uniform(0.6, 1.5):.2f}",
            }
        )
    return rows


def _claims(month: str, policies: list[dict], rng: random.Random) -> list[dict]:
    rows = []
    end = month_end(month)
    for i in range(1, 11):
        p = policies[(i * 7) % len(policies)]
        start = date.fromisoformat(p["effective_date"])
        loss = start + timedelta(days=rng.randrange(0, (end - start).days + 1))
        size = {"CA": 1600, "XL": 2900, "CE": 520}[p["program_code"]] * (1 + MONTHS.index(month))
        paid = size * rng.uniform(0.2, 0.9)
        rows.append(
            {
                "claim_number": f"CL-{month[5:]}-{i:03d}",
                "policy_number": p["policy_number"],
                "loss_date": loss.isoformat(),
                "paid_amount": f"{paid:.2f}",
                "case_reserve": f"{size * rng.uniform(0.3, 1.0):.2f}",
            }
        )
    return rows


def files(month: str) -> dict[str, dict]:
    """Return both files of a month: rows as sent, plus the sender's own control total."""
    rng = random.Random(f"files-{month}")
    premium = _policies(month, rng)
    claims = _claims(month, premium, rng)

    # Totals are taken before the formatting faults: the sender's system knows the true amounts.
    if month == "2026-11":
        claims[2]["policy_number"] = claims[2]["policy_number"].replace("-2611-", "-2161-")
        claims[5]["loss_date"] = "2026-08-14"
        premium[4]["state"] = premium[4]["state"].lower()
        premium[9]["expiry_date"] = premium[9]["effective_date"]
        premium.append(dict(premium[11]))
    if month == "2026-10":
        claims[1]["paid_amount"] = "-" + claims[1]["paid_amount"]

    totals = {
        "premium": round(sum(float(r["written_premium"]) for r in premium), 2),
        "claims": round(sum(float(r["paid_amount"]) for r in claims), 2),
    }
    if month == "2026-11":
        big = premium[1]
        big["written_premium"] = f"{float(big['written_premium']):,.2f}"
    return {
        "premium": {"rows": premium, "fields": PREMIUM_FIELDS, "control_total": totals["premium"]},
        "claims": {"rows": claims, "fields": CLAIM_FIELDS, "control_total": totals["claims"]},
    }


def as_csv(month: str, kind: str) -> str:
    f = files(month)[kind]
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=f["fields"], lineterminator="\n")
    w.writeheader()
    w.writerows(f["rows"])
    out.write(f"TRAILER,rows={len(f['rows'])},total={f['control_total']:.2f}\n")
    return out.getvalue()
