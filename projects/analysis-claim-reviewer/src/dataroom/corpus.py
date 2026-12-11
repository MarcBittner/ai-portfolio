"""Synthetic data room: five deliberately messy files for a fictional company."""

import json

MONTHS = [f"2024-{m:02d}" for m in (12,)] + [f"2025-{m:02d}" for m in range(1, 13)]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# canonical name, billed-as, segment, signed, MRR at 2024-12, MRR at 2025-12, start month idx, churn after idx
CUSTOMERS = [
    ("Halcyon Freight", "HALCYON FREIGHT INC.", "Logistics", "2021-03", 150000, 210000, 0, None),
    ("Brightline Retail", "Brightline Retail, LLC", "Retail", "2020-09", 80000, 100000, 0, None),
    ("Ostara Health", "Ostara Health", "Healthcare", "2022-01", 70000, 95000, 0, None),
    ("Pinecrest Foods", "PINECREST FOODS CO", "Retail", "2021-11", 60000, 66000, 0, None),
    ("Lumen Marine", "Lumen Marine Ltd", "Logistics", "2022-06", 55000, 55000, 0, None),
    ("Tidewater Energy", "Tidewater Energy Inc", "Energy", "2021-05", 50000, 70000, 0, None),
    ("Redwood Capital", "Redwood Capital", "Financial", "2020-02", 45000, 40000, 0, None),
    ("Cobalt Dental", "Cobalt Dental Group", "Healthcare", "2022-08", 40000, 0, 0, 6),
    ("Marlow Textiles", "MARLOW TEXTILES", "Retail", "2021-07", 35000, 0, 0, 9),
    ("Vantage Auto", "Vantage Auto, Inc.", "Logistics", "2022-10", 30000, 36000, 0, None),
    ("Sable Media", "Sable Media", "Media", "2023-01", 25000, 25000, 0, None),
    ("Quill Legal", "QUILL LEGAL LLP", "Financial", "2023-03", 20000, 28000, 0, None),
    ("Zephyr Labs", "Zephyr Labs", "Healthcare", "2025-03", 30000, 45000, 3, None),
    ("Orchard Bio", "Orchard Bio, Inc.", "Healthcare", "2025-07", 25000, 32000, 7, None),
]


def mrr_path(start, end, first, churn_after):
    out = []
    n = len(MONTHS) - 1
    for i in range(len(MONTHS)):
        if i < first or (churn_after is not None and i > churn_after):
            out.append(0)
            continue
        if churn_after is not None:
            out.append(start)
        else:
            span = max(n - first, 1)
            out.append(round(start + (end - start) * (i - first) / span, -2))
    return out


def clean_billing():
    rows = []
    for name, billed, _seg, _signed, s, e, first, churn in CUSTOMERS:
        for m, v in zip(MONTHS, mrr_path(s, e, first, churn), strict=True):
            if v:
                rows.append((name, billed, m, int(v)))
    return rows


def fmt_month(m: str, style: int) -> str:
    y, mo = m.split("-")
    if style == 0:
        return m
    if style == 1:
        return f"{MON[int(mo) - 1]}-{y[2:]}"
    return f"{mo}/{y}"


def money(v: int, style: int) -> str:
    return f"${v:,}" if style == 0 else f"{v:,}.00" if style == 1 else str(v)


def billing_csv() -> bytes:
    lines = ["Entity,Mth,Billed MRR (USD)"]
    for i, (_name, billed, m, v) in enumerate(clean_billing()):
        lines.append(f'"{billed}",{fmt_month(m, i % 3)},"{money(v, i % 3)}"')
        if billed.startswith("HALCYON") and m == "2025-12":
            lines.append(f'"{billed}",{fmt_month(m, i % 3)},"{money(v, i % 3)}"')
        if billed.startswith("Redwood") and m == "2025-08":
            lines.append(f'"{billed}",2025-08,"(1,200)"')
    lines.insert(40, "")
    lines.insert(77, '"HALCYON FREIGHT INC.",2025-13,"5,000"')
    lines.append("Total,,\"9,841,200\"")
    return ("\r\n".join(lines) + "\r\n").encode("utf-8-sig")


def customers_json() -> bytes:
    rows = [{"account_id": f"A{100 + i}", "legal_name": name, "segment": seg, "signed": signed}
            for i, (name, _b, seg, signed, *_rest) in enumerate(CUSTOMERS)]
    return json.dumps({"exported": "2026-01-05", "accounts": rows}, indent=1).encode()


def quarter_billing(q: int) -> int:
    months = [f"2025-{m:02d}" for m in range(3 * q - 2, 3 * q + 1)]
    return sum(v for _n, _b, m, v in clean_billing() if m in months)


def pnl_csv() -> bytes:
    gm = 0.713
    head = ["Line item", "Q1-25", "Q2-25", "Q3-25", "Q4-25"]
    rev = [quarter_billing(q) for q in (1, 2, 3, 4)]
    cogs = [round(r * (1 - gm), -2) for r in rev]
    rows = [head,
            ["Revenue"] + [f"{r:,}" for r in rev],
            ["COGS"] + [f"({int(c):,})" for c in cogs],
            ["Gross profit"] + [f"{int(r - c):,}" for r, c in zip(rev, cogs, strict=True)],
            ["Opex"] + [f"({int(r * 0.55):,})" for r in rev]]
    return ("\n".join(",".join(f'"{c}"' if "," in c else c for c in r) for r in rows) + "\n").encode()


def ar_tsv() -> bytes:
    rows = [("INV-1041", "Halcyon Freight", 12, 118000), ("INV-1042", "Brightline Retail", 35, 96000),
            ("INV-1043", "Ostara Health", 8, 84000), ("INV-1044", "Pinecrest Foods", 64, 71000),
            ("INV-1045", "Lumen Marine", 5, 66000), ("INV-1046", "Tidewater Energy", 41, 82000),
            ("INV-1047", "Redwood Capital", 95, 30000), ("INV-1048", "Vantage Auto", 22, 43000),
            ("INV-1049", "Sable Media", 3, 30000), ("INV-1050", "Quill Legal", 17, 34000),
            ("INV-1051", "Zephyr Labs", 28, 54000), ("INV-1052", "Orchard Bio", 9, 38000),
            ("INV-1053", "Halcyon Freight", 47, 90000), ("INV-1054", "Ostara Health", 30, 92000)]
    lines = ["Invoice\tCustomer\tDays past due\tOpen amount"]
    lines += [f"{a}\t{b}\t{c}\t{d}" for a, b, c, d in rows]
    lines.insert(9, "INV-1055\tMarlow Textiles\t120\tsee collections note")
    return ("\n".join(lines) + "\n").encode()


DECK = """Company overview - year end 2025

ARR reached $9.6M at year end.
ARR grew 35% year over year.
Net revenue retention: 124%.
Gross revenue retention is above 85%.
Logo retention of 83%.
Our largest customer is under 15% of ARR.
Gross margin held at 71% for 2025.
Less than 5% of receivables are more than 90 days past due.
CAC payback is 9 months.
Best-in-class team and culture.
"""


def deck_txt() -> bytes:
    return DECK.encode()


def dataroom() -> dict[str, bytes]:
    return {
        "billing_export.csv": billing_csv(),
        "accounts.json": customers_json(),
        "pnl_2025.csv": pnl_csv(),
        "ar_aging.tsv": ar_tsv(),
        "management_deck.txt": deck_txt(),
    }
