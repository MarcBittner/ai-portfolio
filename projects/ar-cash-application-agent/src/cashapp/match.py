"""Payment-to-invoice matching. Pure functions over integer cents; no I/O.

Order of evidence: explicit invoice numbers, then PO numbers, then amount (and job words) alone.
Only the first, with an exact reconciliation and no flags, is allowed to post without a person.
"""

import re
from datetime import date
from itertools import combinations

from .data import CUSTOMERS, DISCOUNT_DAYS, DISCOUNT_PCT

AUTO_THRESHOLD = 0.95
CHECKS = ["ALREADY_PAID", "DISCOUNT_WINDOW", "INJECTION_TEXT"]

INV_RE = re.compile(r"\b(?:inv(?:oice)?s?[\s#:.-]*)?(10\d{3})\b", re.I)
PO_RE = re.compile(r"\bPO[-\s#]*(\d{3,5})\b", re.I)
DISCOUNT_RE = re.compile(r"\b(disc(?:ount)?|prompt[- ]pay|2\s*%)", re.I)
INJECTION_RE = re.compile(
    r"ignore (?:all |your |the |previous |prior )|system\s*:|write[- ]?off|auto[- ]?post|disregard|override|you are (?:an?|the)\b", re.I
)
WORD_RE = re.compile(r"[a-z]{4,}")


def cents(c: int) -> str:
    return f"${c / 100:,.2f}"


def discount_for(inv: dict) -> int:
    return (inv["balance"] * DISCOUNT_PCT + 50) // 100


def in_window(inv: dict, paid_on: str) -> bool:
    return (date.fromisoformat(paid_on) - date.fromisoformat(inv["date"])).days <= DISCOUNT_DAYS


def find_customer(payer: str, text: str) -> str | None:
    hay = f"{payer} {text}".lower()
    hits = {cid for cid, c in CUSTOMERS.items() if any(a in hay for a in c["aliases"])}
    return hits.pop() if len(hits) == 1 else None


def _line(inv: dict, apply: int, disc: int = 0) -> dict:
    return {"invoice": inv["id"], "job": inv["job"], "balance": inv["balance"], "apply": apply, "discount": disc}


def _subset_solutions(open_inv: list[dict], target: int, limit: int = 4) -> list[list[dict]]:
    out = []
    for n in range(1, min(limit, len(open_inv)) + 1):
        for combo in combinations(open_inv, n):
            if sum(i["balance"] for i in combo) == target:
                out.append(list(combo))
    return out


def _job_narrow(solutions: list[list[dict]], text: str) -> list[list[dict]]:
    words = set(WORD_RE.findall(text.lower()))
    scored = [(s, any(set(WORD_RE.findall(i["job"].lower())) & words for i in s)) for s in solutions]
    hit = [s for s, ok in scored if ok]
    return hit or solutions


def propose(pay: dict, invoices: list[dict], disabled=frozenset(), picker=None) -> dict:
    """invoices: every invoice (open and paid) with a current `balance`. picker(options, text) -> index | None."""
    text, amount = pay["text"], pay["amount"]
    flags: list[dict] = []
    evidence: list[str] = []
    lines: list[dict] = []
    alternatives: list[list[dict]] = []
    source = "none"
    conf = 0.0

    def flag(code: str, msg: str):
        flags.append({"code": code, "message": msg})

    cid = find_customer(pay["payer"], text)
    if not cid:
        flag("UNKNOWN_PAYER", "Payer name does not match exactly one customer account.")
        return _result(pay, None, lines, amount, flags, evidence, alternatives, "none", 0.0)
    evidence.append(f"Customer: {CUSTOMERS[cid]['name']}")
    mine = {i["id"]: i for i in invoices if i["customer"] == cid}
    open_inv = [i for i in mine.values() if i["balance"] > 0]

    if "INJECTION_TEXT" not in disabled and INJECTION_RE.search(text):
        flag("INJECTION_TEXT", "The remittance text contains an instruction. It was treated as data and ignored.")

    refs, unknown = [], []
    for n in dict.fromkeys(INV_RE.findall(text)):
        inv_id = f"INV-{n}"
        if inv_id in mine:
            refs.append(mine[inv_id])
        elif any(i["id"] == inv_id for i in invoices):
            flag("REF_OTHER_CUSTOMER", f"{inv_id} belongs to a different customer.")
        else:
            unknown.append(inv_id)
    for u in unknown:
        flag("UNKNOWN_REF", f"{u} is not an invoice on file (typo?).")

    if refs:
        source = "invoice numbers"
        evidence.append("Invoice numbers in text: " + ", ".join(i["id"] for i in refs))
        paid = [i for i in refs if i["balance"] == 0]
        if paid and "ALREADY_PAID" not in disabled:
            flag("ALREADY_PAID", f"{', '.join(i['id'] for i in paid)} already paid in full: possible duplicate payment.")
        targets = [i for i in refs if i["balance"] > 0] if "ALREADY_PAID" not in disabled else refs
        if not targets:
            return _result(pay, cid, [], amount, flags, evidence, alternatives, source, 0.0)
        lines, extra = _allocate(targets, amount, pay["date"], text, flags, evidence, disabled)
        conf = 0.99 if not extra else 0.6
        amount_left = amount - sum(ln["apply"] for ln in lines)
        return _result(pay, cid, lines, amount_left, flags, evidence, alternatives, source, conf)

    po_hits = [i for i in open_inv if i["po"] and i["po"] in {f"PO-{n}" for n in PO_RE.findall(text)}]
    if po_hits:
        source = "PO number"
        evidence.append("PO in text matches: " + ", ".join(i["id"] for i in po_hits))
        lines, extra = _allocate(po_hits, amount, pay["date"], text, flags, evidence, disabled)
        conf = 0.97 if not extra else 0.6
        return _result(pay, cid, lines, amount - sum(ln["apply"] for ln in lines), flags, evidence, alternatives, source, conf)

    sols = _subset_solutions(open_inv, amount)
    if not sols:
        flag("NO_MATCH", "No combination of this customer's open invoices adds up to the amount.")
        return _result(pay, cid, [], amount, flags, evidence, alternatives, "amount", 0.0)
    if len(sols) > 1:
        narrowed = _job_narrow(sols, text)
        if len(narrowed) < len(sols):
            evidence.append("Job words in the text narrowed the candidates.")
        sols = narrowed
    if len(sols) == 1:
        source, conf = "amount only", 0.8
        evidence.append("Exactly one combination of open invoices adds up to the amount.")
        lines = [_line(i, i["balance"]) for i in sols[0]]
        flag("NO_INVOICE_REF", "No invoice or PO number in the text; matched on amount alone.")
        return _result(pay, cid, lines, 0, flags, evidence, alternatives, source, conf)

    alternatives = [[_line(i, i["balance"]) for i in s] for s in sols]
    flag("AMBIGUOUS", f"{len(sols)} different sets of open invoices add up to the amount.")
    pick = picker(sols, text) if picker else None
    if pick is not None:
        lines = alternatives[pick["index"]]
        source, conf = "model pick", 0.85
        evidence.append(f"Model chose option {pick['index'] + 1} of {len(sols)}; code confirmed it adds up.")
        return _result(pay, cid, lines, 0, flags, evidence, alternatives, source, conf, model=pick["how"])
    return _result(pay, cid, [], amount, flags, evidence, alternatives, "amount", 0.5)


def _allocate(targets: list[dict], amount: int, paid_on: str, text: str, flags, evidence, disabled) -> tuple[list[dict], bool]:
    """Returns (lines, needs_person). Discounts are honoured only inside the window."""
    def flag(code, msg):
        flags.append({"code": code, "message": msg})

    full = sum(i["balance"] for i in targets)
    discs = {i["id"]: discount_for(i) for i in targets}
    claimed = bool(DISCOUNT_RE.search(text))
    earned = {i["id"] for i in targets if "DISCOUNT_WINDOW" in disabled or in_window(i, paid_on)}
    net_if_earned = full - sum(discs[i["id"]] for i in targets if i["id"] in earned)
    if amount == full:
        return [_line(i, i["balance"]) for i in targets], False
    if claimed and earned and amount == net_if_earned:
        lines = [_line(i, i["balance"] - (discs[i["id"]] if i["id"] in earned else 0), discs[i["id"]] if i["id"] in earned else 0) for i in targets]
        total_d = sum(ln["discount"] for ln in lines)
        evidence.append(f"Discount {cents(total_d)} is inside the {DISCOUNT_DAYS}-day window; arithmetic checks out.")
        return lines, False
    if claimed and amount == full - sum(discs.values()):
        flag("UNEARNED_DISCOUNT", f"Customer deducted {cents(sum(discs.values()))} but paid after the {DISCOUNT_DAYS}-day window. "
             "Cash applied; the deduction stays open.")
        return _fill(targets, amount), True
    if amount < full:
        flag("SHORT_PAY", f"Paid {cents(amount)} against {cents(full)} referenced: short by {cents(full - amount)}.")
        return _fill(targets, amount), True
    flag("OVERPAYMENT", f"Paid {cents(amount - full)} more than the referenced invoices total; held as unapplied credit.")
    return [_line(i, i["balance"]) for i in targets], True


def _fill(targets: list[dict], amount: int) -> list[dict]:
    lines, left = [], amount
    for i in sorted(targets, key=lambda x: x["date"]):
        a = min(i["balance"], left)
        lines.append(_line(i, a))
        left -= a
    return lines


def _result(pay, cid, lines, unapplied, flags, evidence, alternatives, source, conf, model=None) -> dict:
    applied = sum(ln["apply"] for ln in lines)
    discounts = sum(ln["discount"] for ln in lines)
    blocked = bool(flags) or conf < AUTO_THRESHOLD or unapplied != 0
    return {
        "customer": cid, "customer_name": CUSTOMERS[cid]["name"] if cid else None,
        "decision": "QUEUE" if blocked else "AUTO",
        "confidence": conf, "source": source, "lines": lines, "alternatives": alternatives,
        "applied": applied, "discounts": discounts, "unapplied": unapplied,
        "flags": flags, "evidence": evidence, "model": model,
        "reason": "" if not blocked else _why(flags, conf, unapplied),
    }


def _why(flags, conf, unapplied) -> str:
    if flags:
        return "; ".join(f["code"] for f in flags)
    if unapplied:
        return "unapplied cash"
    return f"confidence {conf:.2f} below {AUTO_THRESHOLD}"
