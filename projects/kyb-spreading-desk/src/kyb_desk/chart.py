"""The canonical chart of accounts, the tie-out identities and the label mapper."""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

ACCOUNTS: dict[str, dict] = {}


def _acc(aid: str, name: str, stmt: str, total: bool = False) -> None:
    ACCOUNTS[aid] = {"id": aid, "name": name, "stmt": stmt, "total": total}


for _a in [
    ("revenue", "Revenue", "is", False), ("cogs", "Cost of goods sold", "is", False), ("gross_profit", "Gross profit", "is", True),
    ("payroll", "Payroll", "is", False), ("rent", "Rent and occupancy", "is", False), ("marketing", "Marketing", "is", False),
    ("depreciation", "Depreciation", "is", False), ("other_opex", "Other operating expense", "is", False), ("total_opex", "Total operating expenses", "is", True),
    ("operating_income", "Operating income", "is", True), ("interest_expense", "Interest expense", "is", False), ("other_income", "Other income", "is", False),
    ("pretax_income", "Income before tax", "is", True), ("income_tax", "Income tax", "is", False), ("net_income", "Net income", "is", True),
    ("cash", "Cash", "bs", False), ("receivables", "Receivables", "bs", False), ("inventory", "Inventory", "bs", False),
    ("other_current_assets", "Other current assets", "bs", False), ("total_current_assets", "Total current assets", "bs", True),
    ("fixed_assets", "Fixed assets, net", "bs", False), ("other_assets", "Other assets", "bs", False), ("total_assets", "Total assets", "bs", True),
    ("payables", "Payables", "bs", False), ("accrued", "Accrued expenses", "bs", False), ("current_ltd", "Current portion of debt", "bs", False),
    ("other_current_liab", "Other current liabilities", "bs", False), ("total_current_liab", "Total current liabilities", "bs", True),
    ("long_term_debt", "Long-term debt", "bs", False), ("shareholder_loans", "Owner loans", "bs", False), ("other_lt_liab", "Other long-term liabilities", "bs", False),
    ("total_liabilities", "Total liabilities", "bs", True), ("paid_in_capital", "Paid-in capital", "bs", False), ("retained_earnings", "Retained earnings", "bs", False),
    ("distributions", "Owner distributions", "bs", False), ("total_equity", "Total equity", "bs", True), ("total_liab_equity", "Total liabilities and equity", "bs", True),
]:
    _acc(*_a)

# total -> (components, sign per component). A printed total must equal the signed sum of its parts.
TIES: dict[str, list[tuple[str, int]]] = {
    "gross_profit": [("revenue", 1), ("cogs", -1)],
    "total_opex": [("payroll", 1), ("rent", 1), ("marketing", 1), ("depreciation", 1), ("other_opex", 1)],
    "operating_income": [("gross_profit", 1), ("total_opex", -1)],
    "pretax_income": [("operating_income", 1), ("interest_expense", -1), ("other_income", 1)],
    "net_income": [("pretax_income", 1), ("income_tax", -1)],
    "total_current_assets": [("cash", 1), ("receivables", 1), ("inventory", 1), ("other_current_assets", 1)],
    "total_assets": [("total_current_assets", 1), ("fixed_assets", 1), ("other_assets", 1)],
    "total_current_liab": [("payables", 1), ("accrued", 1), ("current_ltd", 1), ("other_current_liab", 1)],
    "total_liabilities": [("total_current_liab", 1), ("long_term_debt", 1), ("shareholder_loans", 1), ("other_lt_liab", 1)],
    "total_equity": [("paid_in_capital", 1), ("retained_earnings", 1), ("distributions", 1)],
    "total_liab_equity": [("total_liabilities", 1), ("total_equity", 1)],
}

SECTION_BUCKET = {"opex": "other_opex", "ca": "other_current_assets", "nca": "other_assets", "cl": "other_current_liab", "ltl": "other_lt_liab"}
SECTION_ACCOUNTS = {
    "rev": ["revenue", "cogs"], "opex": ["payroll", "rent", "marketing", "depreciation", "other_opex"],
    "below": ["interest_expense", "other_income", "income_tax"],
    "ca": ["cash", "receivables", "inventory", "other_current_assets"], "nca": ["fixed_assets", "other_assets"],
    "cl": ["payables", "accrued", "current_ltd", "other_current_liab"], "ltl": ["long_term_debt", "shareholder_loans", "other_lt_liab"],
    "eq": ["paid_in_capital", "retained_earnings", "distributions"],
}
HEADER_SECTIONS = {
    "revenue": "rev", "operating expenses": "opex", "other items and taxes": "below", "current assets": "ca", "non-current assets": "nca",
    "current liabilities": "cl", "long-term liabilities": "ltl", "equity": "eq", "members equity": "eq", "partners capital": "eq",
}

LABELS: dict[str, list[str]] = {
    "revenue": ["Net sales", "Revenue", "Gross receipts or sales", "Sales, net of returns", "Sales"],
    "cogs": ["Cost of goods sold", "Cost of sales", "Cost of revenue"],
    "gross_profit": ["Gross profit", "Gross margin"],
    "payroll": ["Salaries and wages", "Payroll and benefits", "Employee compensation", "Wages"],
    "rent": ["Rent", "Occupancy", "Rent and utilities"],
    "marketing": ["Advertising and marketing", "Marketing", "Advertising"],
    "depreciation": ["Depreciation", "Depreciation and amortization"],
    "other_opex": ["Other operating expenses", "General and administrative", "Other expenses"],
    "total_opex": ["Total operating expenses", "Total expenses"],
    "operating_income": ["Operating income", "Income from operations"],
    "interest_expense": ["Interest expense", "Interest paid"],
    "other_income": ["Other income", "Other income (expense), net"],
    "pretax_income": ["Income before taxes", "Pre-tax income"],
    "income_tax": ["Income tax expense", "Provision for income taxes", "State franchise tax"],
    "net_income": ["Net income", "Net earnings"],
    "cash": ["Cash and cash equivalents", "Cash"],
    "receivables": ["Accounts receivable", "Trade receivables", "Accounts receivable, net"],
    "inventory": ["Inventory", "Inventories"],
    "other_current_assets": ["Other current assets"],
    "total_current_assets": ["Total current assets"],
    "fixed_assets": ["Property and equipment, net", "Fixed assets, net", "Equipment, net"],
    "other_assets": ["Other assets", "Deposits and other assets"],
    "total_assets": ["Total assets"],
    "payables": ["Accounts payable", "Trade payables"],
    "accrued": ["Accrued expenses", "Accrued liabilities"],
    "current_ltd": ["Current portion of long-term debt", "Current maturities of notes payable"],
    "other_current_liab": ["Other current liabilities", "Deferred revenue"],
    "total_current_liab": ["Total current liabilities"],
    "long_term_debt": ["Long-term debt", "Notes payable, net of current portion", "Term loan, non-current"],
    "shareholder_loans": ["Loans from shareholders", "Due to members"],
    "other_lt_liab": ["Other long-term liabilities"],
    "total_liabilities": ["Total liabilities"],
    "paid_in_capital": ["Paid-in capital", "Members' capital", "Partners' capital"],
    "retained_earnings": ["Retained earnings", "Accumulated earnings"],
    "distributions": ["Owner distributions", "Distributions to members", "Distributions to partners", "Shareholder distributions"],
    "total_equity": ["Total equity", "Total members' equity", "Total partners' capital", "Total shareholders' equity"],
    "total_liab_equity": ["Total liabilities and equity", "Total liabilities and members' equity"],
}

HAZARD = {"assets", "asset", "liabilities", "liability", "current", "total", "long", "term", "receivable", "receivables", "payable", "payables", "income", "expense", "expenses", "equity", "debt", "loan", "loans", "due", "from", "to"}


def norm(label: str) -> str:
    s = label.lower().replace("&", " and ").replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _tokens(label: str) -> set[str]:
    return set(norm(label).split())


ALIAS: dict[str, str] = {norm(lbl): aid for aid, lbls in LABELS.items() for lbl in lbls}


@dataclass
class Mapping:
    account: str | None
    method: str  # alias | fuzzy | bucket | none
    confidence: float
    status: str  # auto | review
    note: str = ""
    candidates: list[tuple[str, float]] | None = None


def map_label(label: str, section: str, amount_share: float = 0.0) -> Mapping:
    """Map a printed label to an account. amount_share is |amount| as a share of revenue or total assets.

    Exact alias wins. A near match is accepted only when the two labels differ in no word that can flip the meaning
    (assets/liabilities, receivable/payable, current/long-term...). An unknown label inside a section lands in that
    section's catch-all bucket, and is sent to review when it is large enough to move a ratio.
    """
    n = norm(label)
    if n in ALIAS:
        return Mapping(ALIAS[n], "alias", 0.99, "auto")
    allowed = set(SECTION_ACCOUNTS.get(section, [])) | {a for a in ACCOUNTS if ACCOUNTS[a]["total"]}
    scored = sorted(((difflib.SequenceMatcher(None, n, k).ratio(), k) for k in ALIAS), reverse=True)[:3]
    cands = [(ALIAS[k], round(s, 2)) for s, k in scored if s >= 0.6]
    if scored and scored[0][0] >= 0.9:
        best_s, best_k = scored[0]
        diff = _tokens(label) ^ set(best_k.split())
        if not (diff & HAZARD) and ALIAS[best_k] in allowed:
            return Mapping(ALIAS[best_k], "fuzzy", round(best_s, 2), "auto", f"near match to '{best_k}'", cands)
        return Mapping(ALIAS[best_k], "fuzzy", round(best_s, 2), "review", f"close to '{best_k}' but differs in a word that can flip the meaning: {', '.join(sorted(diff & HAZARD)) or 'section'}", cands)
    lt = _tokens(label)
    sub = sorted(((len(k.split()), k) for k in ALIAS if set(k.split()) <= lt and len(k.split()) >= 2), reverse=True)
    if sub:
        k = sub[0][1]
        extra = lt - set(k.split())
        if not (extra & HAZARD) and ALIAS[k] in allowed:
            return Mapping(ALIAS[k], "fuzzy", 0.93, "auto", f"'{k}' plus harmless words: {', '.join(sorted(extra)) or 'none'}", cands)
        return Mapping(ALIAS[k], "fuzzy", 0.7, "review", f"contains '{k}' but also {', '.join(sorted(extra & HAZARD)) or 'words outside this section'}, which can change the meaning", cands)
    if scored and 0.75 <= scored[0][0] < 0.9:
        return Mapping(ALIAS[scored[0][1]], "fuzzy", round(scored[0][0], 2), "review", f"looks like '{scored[0][1]}' but not closely enough to accept without a person", cands)
    bucket = SECTION_BUCKET.get(section)
    if bucket:
        debt_like = section in ("cl", "ltl") and keyword_hint(label, section) not in (None,) and keyword_hint(label, section)[0] != bucket
        material = section in ("cl", "ltl") and (amount_share >= 0.015 or debt_like)
        return Mapping(bucket, "bucket", 0.5, "review" if material else "auto", ("a liability this size could be debt, so a person decides" if material else "kept in the section's other line"), cands)
    return Mapping(None, "none", 0.0, "review", "no match and no catch-all line in this section", cands)

KEYWORD_HINTS = [
    ("lease", "long_term_debt"), ("financing", "long_term_debt"), ("borrowing", "long_term_debt"), ("loan payable", "long_term_debt"), ("mortgage", "long_term_debt"), ("term loan", "long_term_debt"), ("note payable", "long_term_debt"), ("line of credit", "current_ltd"),
    ("guaranteed payment", "payroll"), ("salar", "payroll"), ("wage", "payroll"), ("contractor", "payroll"), ("owner draw", "distributions"), ("draw", "distributions"),
    ("management fee", "other_opex"), ("mgmt fee", "other_opex"), ("insurance", "other_opex"), ("clearing", "other_current_liab"), ("prepaid", "other_current_assets"),
    ("deposit", "other_current_assets"), ("due from", "other_assets"), ("shareholder loan", "shareholder_loans"), ("member loan", "shareholder_loans"),
]


def keyword_hint(label: str, section: str) -> tuple[str, str] | None:
    n = norm(label)
    for kw, acct in KEYWORD_HINTS:
        if kw in n and acct in SECTION_ACCOUNTS.get(section, []):
            return acct, kw
    return None
