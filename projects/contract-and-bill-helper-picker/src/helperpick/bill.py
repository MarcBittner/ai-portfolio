"""The made-up cloud bill of 2026 in columns of the open FOCUS cost format, and the monthly invoice pages."""

import calendar
import random
from functools import lru_cache

COLUMNS = ("BillingPeriodStart", "ChargePeriodStart", "ChargePeriodEnd", "ChargeCategory", "ChargeClass", "ChargeDescription", "ServiceName",
           "SubAccountName", "PublisherName", "BilledCost", "EffectiveCost", "ListCost", "ContractedCost", "CommitmentDiscountStatus", "BillingCurrency")
MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]
PLATFORM, SELLER = "Cloud platform", "Marketplace seller"
DAYS = (1, 5, 9, 13, 17, 21, 25)
COMMITMENT = 18000
ACCOUNTS = ("warehouse-prod", "warehouses-prod", "finance-prod", "web-prod")
# service: (meter, accounts, lowest and highest list amount of one period)
METERS = [
    ("SQL Database", "vCore hours", ("warehouse-prod", "finance-prod", "web-prod"), 60, 140),
    ("SQL Database", "Data stored", ("warehouse-prod", "finance-prod", "web-prod"), 10, 30),
    ("Virtual Machines", "D4 compute hours", ACCOUNTS, 40, 110),
    ("Virtual Machines", "D8 compute hours", ACCOUNTS, 60, 150),
    ("Storage", "Hot data", ACCOUNTS, 10, 35),
    ("Storage", "Cool data", ACCOUNTS, 4, 14),
    ("Storage", "Operations", ACCOUNTS, 2, 9),
    ("Bandwidth", "Data sent out", ACCOUNTS, 2, 12),
    ("Backup", "Protected systems", ("warehouse-prod", "finance-prod", "web-prod"), 8, 14),
    ("Backup", "Stored backup", ("warehouse-prod", "finance-prod", "web-prod"), 5, 18),
    ("Report Hosting", "Report server", ("finance-prod",), 20, 34),
]


def billed_rate(service, month):
    """The discount the reseller really gave. It is late with the database change: 8 percent until September."""
    if service == "SQL Database":
        return 12 if month >= "2026-10" else 8
    if service == "Storage":
        return 7 if month >= "2026-04" else 5
    return 6 if service == "Virtual Machines" else 0


def row(month, start, end, category, service, account, text, billed, effective=None, listed=None, contracted=None, publisher=PLATFORM, status=None, correction=None):
    return {"BillingPeriodStart": f"{month}-01", "ChargePeriodStart": start, "ChargePeriodEnd": end, "ChargeCategory": category, "ChargeClass": correction,
            "ChargeDescription": text, "ServiceName": service, "SubAccountName": account, "PublisherName": publisher,
            "BilledCost": round(billed, 2), "EffectiveCost": round(billed if effective is None else effective, 2),
            "ListCost": round(billed if listed is None else listed, 2), "ContractedCost": round(billed if contracted is None else contracted, 2),
            "CommitmentDiscountStatus": status, "BillingCurrency": "USD"}


@lru_cache(maxsize=1)
def rows():
    rng = random.Random(2026)
    out = []
    for month in MONTHS:
        start_of_month = len(out)
        last = calendar.monthrange(2026, int(month[5:]))[1]
        for i, day in enumerate(DAYS):
            start = f"{month}-{day:02d}"
            end = f"{month}-{(DAYS[i + 1] if i + 1 < len(DAYS) else last):02d}"
            for service, meter, accounts, low, high in METERS:
                if service == "Report Hosting" and month >= "2026-10":
                    continue
                for account in accounts:
                    listed = rng.randint(low, high)
                    if meter == "D8 compute hours" and account == "warehouse-prod" and month >= "2026-03":
                        share = 214.29 if i < 6 else 214.26
                        out.append(row(month, start, end, "Usage", service, account, f"{meter}, covered by commitment", 0, effective=share, listed=250, contracted=235, status="Used"))
                        continue
                    net = listed * (100 - billed_rate(service, month)) / 100
                    out.append(row(month, start, end, "Usage", service, account, meter, net, listed=listed))
        first, until = f"{month}-01", f"{month}-{last:02d}"
        price = 400 + rng.randint(0, 80)
        out.append(row(month, first, until, "Usage", "SQL Database", "finance-prod", "Marketplace: database tuning add-on", price, publisher=SELLER))
        out.append(row(month, first, until, "Purchase", "Support", "finance-prod", "Business support plan", 950 if month == "2026-11" else 900))
        if month == "2026-03":
            out.append(row(month, first, until, "Purchase", "Virtual Machines", "warehouse-prod", "One-year commitment for virtual machines", COMMITMENT, effective=0))
        if month == "2026-05":
            out.append(row(month, first, until, "Credit", "Backup", "web-prod", "Credit for a failed nightly backup", -350))
        if month == "2026-07":
            out.append(row(month, first, until, "Credit", "Support", "finance-prod", "Credit for a missed response time", -90))
        if month == "2026-09":
            out.append(row(month, "2026-08-01", "2026-08-31", "Usage", "Storage", "warehouses-prod", "Correction of August storage use", -212.4, correction="Correction"))
        if month == "2026-10":
            out.append(row(month, first, f"{month}-05", "Usage", "Report Hosting", "finance-prod", "Report server", 64))
        taxable = sum(r["BilledCost"] for r in out[start_of_month:])
        out.append(row(month, first, until, "Tax", "Tax", "finance-prod", "Sales tax 6.5 percent", round(taxable * 0.065, 2)))
    return out


def money(value):
    return f"{value:,.2f}"


def invoice(month):
    """One invoice page as text: every service with its list amount, discount and billed amount."""
    mine = [r for r in rows() if r["BillingPeriodStart"] == f"{month}-01"]
    name = f"{calendar.month_name[int(month[5:])]} 2026"
    lines = [f"Invoice for {name}. Amounts in US dollars."]
    usage = [r for r in mine if r["ChargeCategory"] == "Usage" and not r["ChargeClass"] and r["PublisherName"] == PLATFORM]
    for service in dict.fromkeys(r["ServiceName"] for r in usage):
        billed = [r for r in usage if r["ServiceName"] == service and r["CommitmentDiscountStatus"] is None]
        listed, net = sum(r["ListCost"] for r in billed), sum(r["BilledCost"] for r in billed)
        covered = " Usage covered by the commitment is billed at 0.00." if any(r["CommitmentDiscountStatus"] for r in usage if r["ServiceName"] == service) else ""
        lines.append(f"{service}: list amount {money(listed)}, discount {round(100 * (1 - net / listed))} percent, billed {money(net)}.{covered}")
    for r in mine:
        if r["PublisherName"] == SELLER or r["ChargeCategory"] in ("Purchase", "Credit") or r["ChargeClass"]:
            lines.append(f"{r['ChargeDescription']}: billed {money(r['BilledCost'])}.")
    lines.append(f"Tax: {money(sum(r['BilledCost'] for r in mine if r['ChargeCategory'] == 'Tax'))}.")
    lines.append(f"Total of this invoice: {money(sum(r['BilledCost'] for r in mine))}.")
    return " ".join(lines)


def invoice_passages():
    return [{"id": f"INV-{m[5:]}", "doc": "INV", "title": f"Invoice {calendar.month_name[int(m[5:])]} 2026", "dated": f"{m}-01", "text": invoice(m)} for m in MONTHS]
