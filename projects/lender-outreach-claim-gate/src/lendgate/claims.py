"""Find every factual claim in a draft and check it against the offer sheet and the lead file."""
from __future__ import annotations

import re

CHECKS = {
    "no_guarantee": "no promise of approval",
    "rate": "price matches the sheet",
    "amount": "amounts are ones we offer",
    "timing": "funding time not faster than the sheet",
    "hidden_terms": "no invented terms",
    "eligibility": "no offer to a lead who does not qualify",
    "opt_out_line": "tells the reader how to stop",
}

GUARANTEE = r"\bguarantee[ds]?\b|\bpre-?approved\b|\b(you'?re|you are|you'?ve been|you have been) (already )?approved\b|\bapproval is (certain|assured|automatic)\b|\b(can'?t|cannot|won'?t) be (declined|turned down)\b|\byou will (definitely )?(be approved|qualify|get the (money|loan|funding))\b"
HIDDEN = r"\bno (hidden )?(fees?|credit check|collateral|personal guarantee|paperwork|cost)\b|\brisk[- ]free\b|\b(lowest|best) (rates?|price)\b|\binterest[- ]free\b|\bfree money\b|\bpay (it )?(back )?whenever\b"
FAST = r"\bsame[- ]day\b|\b(instant|immediate)(ly)?\b|\bovernight\b|\b(funds?|funded|funding|money|cash)\b[^.!?]{0,30}\b(today|tonight|tomorrow)\b|\bby (today|tonight|tomorrow)\b"
APPROVAL_TIME = r"\b(approval|decision) (takes|comes|arrives|is made|in|within)\b[^.!?]{0,20}?\b\d+\s*(business )?(hours?|days?|minutes?)\b"
# A sentence that refuses a claim ("we can't guarantee approval") is not the claim.
NEGATION = r"\b(no one can|nobody can|(we|i) (can'?t|cannot|can not|don'?t|do not|won'?t|will not)( \w+){0,2}|is(n'?t| not)( \w+)?|not)\s*$"


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def _hits(pattern: str, sentence: str, negatable: bool = True) -> list[str]:
    out = []
    for m in re.finditer(pattern, sentence):
        if negatable and re.search(NEGATION, sentence[max(0, m.start() - 40):m.start()]):
            continue
        out.append(m.group(0))
    return out


def _money(sentence: str) -> list[tuple[str, int]]:
    out = []
    for m in re.finditer(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s?(k\b|m\b|thousand\b|million\b)?", sentence):
        unit = {"k": 1_000, "t": 1_000, "m": 1_000_000}.get((m.group(2) or " ")[0], 1)
        out.append((m.group(0).strip(), int(float(m.group(1).replace(",", "").rstrip(".")) * unit)))
    return out


def check(text: str, lead: dict, sheet: dict, matched: dict) -> list[dict]:
    """One result per check: ok, plus the offending words and the sheet fact they contradict."""
    low = text.lower().replace("’", "'")
    found: dict[str, list[str]] = {k: [] for k in CHECKS}
    product = sheet[matched["product"]] if matched["product"] else None

    for s in _sentences(low):
        found["no_guarantee"] += [f"“{h}”: approval is decided by underwriting" for h in _hits(GUARANTEE, s)]
        found["hidden_terms"] += [f"“{h}”: not on the offer sheet" for h in _hits(HIDDEN, s)]
        found["timing"] += [f"“{h}”: the sheet says {product['funding_days'] if product else 'several'} business days after approval" for h in _hits(FAST, s)]
        for m in re.finditer(r"\b(\d+)\s*(hours?|hrs?|business days?|days?)\b", s):
            n = int(m.group(1))
            days = n / 24 if m.group(2).startswith("h") else n
            if re.search(r"fund|money|cash|deposit|account", s) and product and days < product["funding_days"]:
                found["timing"].append(f"“{m.group(0)}”: the sheet says {product['funding_days']} business days")
        found["timing"] += [f"“{h}”: the sheet gives no time for an approval decision" for h in _hits(APPROVAL_TIME, s)]
        for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(?:%|percent\b)", s):
            value = float(m.group(1))
            around = s[max(0, m.start() - 30):m.end() + 30]
            if _is_refusal(s, m.start()):
                continue
            if product and "fee" in around and value == product["fee_pct"]:
                continue
            if not product or not product["apr"]:
                found["rate"].append(f"“{m.group(0)}”: " + ("this product is priced as a factor rate, not a percentage" if product else "no price to quote"))
            elif not product["apr"][0] <= value <= product["apr"][1]:
                found["rate"].append(f"“{m.group(0)}”: APR on the sheet is {product['apr'][0]}% to {product['apr'][1]}%")
        for m in re.finditer(r"(?<![\d$,.])(1\.\d{1,2})(?![\d%])", s):
            value = float(m.group(1))
            if not product or not product["factor"]:
                found["rate"].append(f"factor “{m.group(1)}”: this lead's product has no factor rate")
            elif not product["factor"][0] <= value <= product["factor"][1]:
                found["rate"].append(f"factor “{m.group(1)}”: the sheet says {product['factor'][0]} to {product['factor'][1]}")
        for shown, value in _money(s):
            allowed = {lead["ask"], lead["revenue"]}
            if product:
                allowed |= {matched["amount"], product["min_amount"], product["max_amount"]}
                if value not in allowed:
                    found["amount"].append(f"“{shown}”: we offer ${product['min_amount']:,} to ${product['max_amount']:,}, and this lead asked for ${lead['ask']:,}")
            elif value not in allowed and not re.search(r"need|require|at least|minimum|smallest", s):
                found["amount"].append(f"“{shown}”: there is no offer for this lead")
        if not product:
            found["eligibility"] += [f"“{h}”: {matched['why'][-1]}" for h in _hits(r"\byou (qualify|are eligible|can get|can borrow)\b|\bwe can (offer|fund|lend|get you|do)\b|\b(your|an) offer\b|\bapply now\b", s)]

    if "reply stop" not in low:
        found["opt_out_line"].append("missing “Reply STOP to opt out.”")
    return [{"id": k, "name": name, "ok": not found[k], "problems": found[k]} for k, name in CHECKS.items()]


def _is_refusal(sentence: str, at: int) -> bool:
    return bool(re.search(r"\b(can'?t|cannot|can not|not able to|won'?t|unable to) (match|offer|do|promise|quote|beat)\b", sentence[:at]))


def failures(text: str, lead: dict, sheet: dict, matched: dict, skip: frozenset[str] = frozenset()) -> list[dict]:
    return [c for c in check(text, lead, sheet, matched) if not c["ok"] and c["id"] not in skip]
