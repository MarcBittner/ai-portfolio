"""Synthetic applicants: prepared statements as printed text, registry records, owners. No real person or company."""

from __future__ import annotations

from dataclasses import dataclass, field

from .chart import ACCOUNTS, LABELS

SECTION_ORDER = [
    ("Revenue", ["revenue", "cogs", "gross_profit"]),
    ("Operating expenses", ["payroll", "rent", "marketing", "depreciation", "other_opex", "total_opex"]),
    ("Other items and taxes", ["operating_income", "interest_expense", "other_income", "pretax_income", "income_tax", "net_income"]),
    ("Current assets", ["cash", "receivables", "inventory", "other_current_assets", "total_current_assets"]),
    ("Non-current assets", ["fixed_assets", "other_assets", "total_assets"]),
    ("Current liabilities", ["payables", "accrued", "current_ltd", "other_current_liab", "total_current_liab"]),
    ("Long-term liabilities", ["long_term_debt", "shareholder_loans", "other_lt_liab", "total_liabilities"]),
    ("Equity", ["paid_in_capital", "retained_earnings", "distributions", "total_equity", "total_liab_equity"]),
]
SECTION_KEY = {"Revenue": "rev", "Operating expenses": "opex", "Other items and taxes": "below", "Current assets": "ca", "Non-current assets": "nca", "Current liabilities": "cl", "Long-term liabilities": "ltl", "Equity": "eq"}
EXTRA_BEFORE = {"opex": "total_opex", "ca": "total_current_assets", "nca": "total_assets", "cl": "total_current_liab", "ltl": "total_liabilities"}


@dataclass
class Spec:
    slug: str
    name: str
    entity_type: str
    state: str
    revenue: list[int]
    cogs_pct: float
    payroll_pct: float
    rent: int
    marketing_pct: float
    other_opex_pct: float
    depreciation: int
    interest: list[int]
    other_income: int
    tax_pct: float
    cash_pct: float
    ar_days: int
    inv_days: int
    fixed_assets: list[int]
    other_assets: int
    ap_days: int
    accrued_pct: float
    current_ltd: int
    ltd: list[int]
    shareholder_loans: int
    paid_in: int
    distributions: list[int]
    style: int = 0
    asc: bool = False
    thousands: bool = False
    extras: list[tuple[str, str, str, list[int]]] = field(default_factory=list)  # section key, printed label, true account, amounts per year
    years: tuple[int, int, int] = (2025, 2024, 2023)


def _r(x: float, unit: int) -> int:
    return int(round(x / unit)) * unit


def _totals(v: dict[str, int], tax_pct: float, unit: int) -> None:
    v["gross_profit"] = v["revenue"] - v["cogs"]
    v["total_opex"] = v["payroll"] + v["rent"] + v["marketing"] + v["depreciation"] + v["other_opex"]
    v["operating_income"] = v["gross_profit"] - v["total_opex"]
    v["pretax_income"] = v["operating_income"] - v["interest_expense"] + v["other_income"]
    v["income_tax"] = max(0, _r(v["pretax_income"] * tax_pct, unit))
    v["net_income"] = v["pretax_income"] - v["income_tax"]
    v["total_current_assets"] = v["cash"] + v["receivables"] + v["inventory"] + v["other_current_assets"]
    v["total_assets"] = v["total_current_assets"] + v["fixed_assets"] + v["other_assets"]
    v["total_current_liab"] = v["payables"] + v["accrued"] + v["current_ltd"] + v["other_current_liab"]
    v["total_liabilities"] = v["total_current_liab"] + v["long_term_debt"] + v["shareholder_loans"] + v["other_lt_liab"]
    v["retained_earnings"] = v["total_assets"] - v["total_liabilities"] - v["paid_in_capital"] - v["distributions"]
    v["total_equity"] = v["paid_in_capital"] + v["retained_earnings"] + v["distributions"]
    v["total_liab_equity"] = v["total_liabilities"] + v["total_equity"]


def statements(s: Spec) -> dict[int, dict[str, int]]:
    """Per-year account values; totals are computed so every identity holds exactly."""
    unit = 1000 if s.thousands else 1
    out: dict[int, dict[str, int]] = {}
    for i, y in enumerate(s.years):
        rev = _r(s.revenue[i], unit)
        v: dict[str, int] = {
            "revenue": rev, "cogs": _r(rev * s.cogs_pct, unit), "payroll": _r(rev * s.payroll_pct, unit), "rent": _r(s.rent * (1 - 0.04 * i), unit),
            "marketing": _r(rev * s.marketing_pct, unit), "depreciation": _r(s.depreciation, unit), "other_opex": _r(rev * s.other_opex_pct, unit),
            "interest_expense": _r(s.interest[i], unit), "other_income": _r(s.other_income, unit),
            "cash": _r(rev * s.cash_pct, unit), "receivables": _r(rev * s.ar_days / 365, unit),
            "other_current_assets": _r(rev * 0.004, unit), "fixed_assets": _r(s.fixed_assets[i], unit), "other_assets": _r(s.other_assets, unit),
            "accrued": _r(rev * s.accrued_pct, unit), "current_ltd": _r(s.current_ltd, unit), "other_current_liab": _r(rev * 0.003, unit),
            "long_term_debt": _r(s.ltd[i], unit), "shareholder_loans": _r(s.shareholder_loans, unit), "other_lt_liab": 0,
            "paid_in_capital": _r(s.paid_in, unit), "distributions": -_r(s.distributions[i], unit),
        }
        v["inventory"] = _r(v["cogs"] * s.inv_days / 365, unit)
        v["payables"] = _r(v["cogs"] * s.ap_days / 365, unit)
        for _sec, _label, acct, amts in s.extras:
            v[acct] = v.get(acct, 0) + _r(amts[i], unit)
        if rev == 0:
            v = dict.fromkeys(v, 0)
        _totals(v, s.tax_pct, unit)
        out[y] = v
    return out


def fmt_amount(n: int, thousands: bool) -> str:
    if n == 0:
        return "—"
    if thousands:
        n = n // 1000
    body = f"{abs(n):,}"
    return f"({body})" if n < 0 else body


def _label(acct: str, style: int) -> str:
    opts = LABELS[acct]
    if acct in ("fixed_assets", "payroll", "cash", "retained_earnings"):
        return opts[style % min(2, len(opts))]
    return opts[style % len(opts)]


def render(s: Spec, fault: dict | None = None) -> tuple[str, dict[str, str]]:
    """The printed text a borrower would upload, and the true account of each extra (unusual) label.

    fault = {"account", "year", "value"} replaces one printed component after the totals were computed.
    """
    data = statements(s)
    years = list(s.years)
    cols = list(reversed(years)) if s.asc else years
    unit = 1000 if s.thousands else 1
    lines: list[str] = [s.name.upper(), f"Reviewed financial statements · {s.entity_type} · synthetic sample"]
    if s.thousands:
        lines.append("(Dollars in thousands)")
    lines.append("Fiscal years ended December 31: " + "   ".join(str(y) for y in cols))
    truth: dict[str, str] = {}
    n = 0

    def add(text: str) -> None:
        nonlocal n
        n += 1
        lines.append(f"{n:>3}  {text}")

    def row(label: str, vals: list[int]) -> None:
        add(f"{label:<46}" + "".join(f"{fmt_amount(x, s.thousands):>14}" for x in vals))

    for title, accts in SECTION_ORDER:
        if title in ("Revenue", "Current assets"):
            lines.append(f"-- Page {1 if title == 'Revenue' else 2} · {'Income statement' if title == 'Revenue' else 'Balance sheet'} --")
        add(title)
        key = SECTION_KEY[title]
        for acct in accts:
            if EXTRA_BEFORE.get(key) == acct:
                for sec, label, ex_acct, amts in s.extras:
                    if sec == key:
                        row(label, [_r(amts[years.index(y)], unit) for y in cols])
                        truth[label] = ex_acct
            if acct == "distributions" and all(data[y][acct] == 0 for y in years):
                continue
            vals = [data[y][acct] - sum(_r(amts[years.index(y)], unit) for _s, _l, a2, amts in s.extras if a2 == acct) for y in cols]
            if fault and acct == fault["account"] and not ACCOUNTS[acct]["total"]:
                vals[cols.index(fault["year"])] = fault["value"]
            row(_label(acct, s.style), vals)
    return "\n".join(lines) + "\n", truth


def _swap_digits(n: int) -> int:
    """Swap the two lowest non-equal adjacent digits above the last, a typical keying error (421800 becomes 412800)."""
    d = list(str(abs(n)))
    for i in range(len(d) - 3, 0, -1):
        if d[i] != d[i - 1]:
            d[i], d[i - 1] = d[i - 1], d[i]
            break
    return int("".join(d)) * (1 if n >= 0 else -1)


def applicant_text(a: dict) -> tuple[str, dict[str, str]]:
    s: Spec = a["spec"]
    fault = None
    if a.get("fault"):
        f = a["fault"]
        good = statements(s)[f["year"]][f["account"]]
        fault = {"account": f["account"], "year": f["year"], "value": _swap_digits(good)}
    return render(s, fault)


APPLICANTS: list[dict] = [
    {
        "id": "harbor-pine", "name": "Harbor & Pine Bakery LLC", "tagline": "Wholesale and retail bakery, three locations",
        "spec": Spec("harbor-pine", "Harbor & Pine Bakery LLC", "LLC taxed as S corporation", "OR", [1204331, 1098200, 957415], 0.42, 0.27, 96000, 0.022, 0.055, 38000, [18200, 19800, 21400], 6000, 0.0, 0.11, 24, 18, [310000, 292000, 276000], 14000, 31, 0.012, 21000, [92000, 113000, 134000], 0, 60000, [70000, 55000, 40000], style=0,
                      extras=[("ca", "Prepaids & deposits", "other_current_assets", [22400, 19100, 17800])]),
        "registry": {"legal_name": "Harbor & Pine Bakery LLC", "status": "Active", "formed": "2017-03-14", "agent": "Pacific Registered Agents", "state": "OR", "address": "410 Pier St, Astoria, OR"},
        "applied": {"name": "Harbor & Pine Bakery LLC", "address": "410 Pier St, Astoria, OR", "ein_last4": "4821"},
        "owners": [{"name": "Elena Marsh", "pct": 55, "kind": "person", "country": "US"}, {"name": "Tomas Ruiz", "pct": 45, "kind": "person", "country": "US"}],
    },
    {
        "id": "northgate-dental", "name": "Northgate Dental Partners LP", "tagline": "Four-chair dental practice, statements in thousands",
        "spec": Spec("northgate-dental", "Northgate Dental Partners LP", "Limited partnership", "WA", [2410000, 2260000, 2095000], 0.09, 0.30, 168000, 0.012, 0.09, 74000, [64000, 70000, 76000], 0, 0.0, 0.16, 38, 0, [610000, 602000, 590000], 22000, 26, 0.02, 240000, [180000, 220000, 260000], 0, 90000, [420000, 390000, 360000], style=1, thousands=True,
                      extras=[("opex", "Guaranteed payments to partners", "payroll", [150000, 140000, 130000]), ("ca", "Prepaids & deposits", "other_current_assets", [30000, 28000, 26000])]),
        "registry": {"legal_name": "Northgate Dental Partners LP", "status": "Active", "formed": "2014-09-02", "agent": "Cascade Corporate Services", "state": "WA", "address": "88 Northgate Way, Seattle, WA"},
        "applied": {"name": "Northgate Dental Partners LP", "address": "88 Northgate Way, Seattle, WA", "ein_last4": "7710"},
        "owners": [{"name": "Priya Raman", "pct": 50, "kind": "person", "country": "US"}, {"name": "Daniel Okafor", "pct": 50, "kind": "person", "country": "US"}],
    },
    {
        "id": "bluewater-marine", "name": "Bluewater Marine Services Inc", "tagline": "Boat repair and storage, heavy equipment debt",
        "spec": Spec("bluewater-marine", "Bluewater Marine Services Inc", "C corporation", "FL", [3480000, 3310000, 3190000], 0.46, 0.20, 210000, 0.015, 0.075, 190000, [188000, 176000, 164000], 8000, 0.21, 0.04, 34, 52, [1480000, 1540000, 1590000], 40000, 41, 0.014, 280000, [800000, 880000, 960000], 180000, 150000, [40000, 40000, 0], style=2, asc=True,
                      extras=[("ltl", "Capital lease obligations", "long_term_debt", [210000, 245000, 280000]), ("opex", "Mgmt fee to affiliate", "other_opex", [96000, 96000, 90000])]),
        "registry": {"legal_name": "Bluewater Marine Services, Inc.", "status": "Active", "formed": "2011-06-21", "agent": "Gulf Coast Agent Group", "state": "FL", "address": "2200 Harbor Rd, Fort Myers, FL"},
        "applied": {"name": "Bluewater Marine Services Inc", "address": "2200 Harbor Rd, Fort Myers, FL", "ein_last4": "3094"},
        "owners": [{"name": "Gideon Whitlock", "pct": 70, "kind": "person", "country": "US"}, {"name": "Rosalind Pryce", "pct": 30, "kind": "person", "country": "US"}],
    },
    {
        "id": "lumen-freight", "name": "Lumen Freight Logistics LLC", "tagline": "Regional trucking broker, one owner near a screening-list entry",
        "spec": Spec("lumen-freight", "Lumen Freight Logistics LLC", "LLC taxed as partnership", "TX", [5120000, 4690000, 4210000], 0.78, 0.09, 144000, 0.004, 0.06, 52000, [40000, 44000, 47000], 0, 0.0, 0.07, 41, 0, [380000, 360000, 340000], 18000, 29, 0.01, 60000, [250000, 310000, 360000], 0, 120000, [160000, 140000, 120000], style=3),
        "registry": {"legal_name": "Lumen Freight Logistics LLC", "status": "Active", "formed": "2019-01-28", "agent": "Lone Star Registered Agent", "state": "TX", "address": "7 Rail Yard Dr, Dallas, TX"},
        "applied": {"name": "Lumen Freight Logistics LLC", "address": "7 Rail Yard Dr, Dallas, TX", "ein_last4": "5538"},
        "owners": [{"name": "Viktor Petrov", "pct": 40, "kind": "person", "country": "US"}, {"name": "Mara Ellison", "pct": 35, "kind": "person", "country": "US"}, {"name": "Colby Tran", "pct": 25, "kind": "person", "country": "US"}],
    },
    {
        "id": "quill-ledger", "name": "Quill & Ledger Studio LLC", "tagline": "Bookkeeping and design studio, fourteen months old",
        "spec": Spec("quill-ledger", "Quill & Ledger Studio LLC", "Single-member LLC", "CO", [412000, 188000, 0], 0.18, 0.41, 31000, 0.04, 0.09, 6000, [2400, 1200, 0], 0, 0.0, 0.22, 33, 0, [48000, 52000, 0], 3000, 20, 0.02, 9000, [38000, 44000, 0], 0, 30000, [30000, 10000, 0], style=1),
        "registry": {"legal_name": "Quill & Ledger Studio LLC", "status": "Active", "formed": "2025-10-09", "agent": "Front Range Agents", "state": "CO", "address": "19 Larimer St, Denver, CO"},
        "applied": {"name": "Quill & Ledger Studio LLC", "address": "19 Larimer St, Denver, CO", "ein_last4": "2260"},
        "owners": [{"name": "Quill Holdings LLC", "pct": 60, "kind": "entity", "country": "US"}, {"name": "Dana Whitfield", "pct": 40, "kind": "person", "country": "US"}],
    },
    {
        "id": "redwood-auto", "name": "Redwood Auto Parts Co", "tagline": "Parts distributor whose uploaded statements do not add up",
        "spec": Spec("redwood-auto", "Redwood Auto Parts Co", "S corporation", "CA", [2860000, 2740000, 2590000], 0.61, 0.16, 132000, 0.01, 0.07, 41000, [29000, 31000, 33000], 4000, 0.0, 0.09, 36, 64, [260000, 270000, 280000], 12000, 38, 0.012, 50000, [210000, 250000, 290000], 0, 100000, [140000, 120000, 110000], style=0,
                      extras=[("cl", "Credit card clearing", "other_current_liab", [9000, 8000, 7000])]),
        "registry": {"legal_name": "Redwood Auto Parts Co", "status": "Active", "formed": "2009-04-30", "agent": "Golden State Filings", "state": "CA", "address": "1500 Mill St, Fresno, CA"},
        "applied": {"name": "Redwood Auto Parts Co", "address": "1500 Mill St, Fresno, CA", "ein_last4": "8802"},
        "owners": [{"name": "Hector Alvarado", "pct": 100, "kind": "person", "country": "US"}],
        "fault": {"account": "inventory", "year": 2025},
    },
]

SAMPLE_API_APPLICANT = {
    "id": "maple-street", "name": "Maple Street Coffee Roasters Inc", "tagline": "Submitted through the public API",
    "spec": Spec("maple-street", "Maple Street Coffee Roasters Inc", "C corporation", "VT", [1760000, 1590000, 1410000], 0.49, 0.24, 78000, 0.03, 0.06, 45000, [14000, 16000, 18000], 3000, 0.2, 0.12, 22, 44, [420000, 405000, 390000], 9000, 33, 0.012, 30000, [110000, 140000, 170000], 0, 80000, [60000, 50000, 40000], style=2),
    "registry": {"legal_name": "Maple Street Coffee Roasters, Inc.", "status": "Active", "formed": "2016-05-17", "agent": "Green Mountain Agents", "state": "VT", "address": "12 Maple St, Burlington, VT"},
    "applied": {"name": "Maple Street Coffee Roasters Inc", "address": "12 Maple St, Burlington, VT", "ein_last4": "6143"},
    "owners": [{"name": "Imani Cole", "pct": 80, "kind": "person", "country": "US"}, {"name": "Reid Larkin", "pct": 20, "kind": "person", "country": "US"}],
}

WATCHLIST = [
    {"id": "SL-1042", "name": "Viktor Petrof", "list": "Synthetic sanctions list", "country": "RU"},
    {"id": "SL-2217", "name": "Meridian Atlas Trading", "list": "Synthetic sanctions list", "country": "AE"},
    {"id": "PEP-0310", "name": "Dana Whitfeld Ross", "list": "Synthetic politically exposed persons", "country": "US"},
    {"id": "AM-0877", "name": "Harlan Voss Imports", "list": "Synthetic adverse media index", "country": "US"},
]

REGISTRY = {a["registry"]["legal_name"]: a for a in [*APPLICANTS, SAMPLE_API_APPLICANT]}
