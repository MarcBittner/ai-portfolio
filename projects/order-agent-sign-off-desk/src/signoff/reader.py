"""Reads a purchase order with rules, and turns the words of any reading into values.

A reading holds strings exactly as they stand in the order. Whoever made it, rules or a model, the same code
looks for each string in the text and parses it."""
import re
from datetime import date

FIELDS = ("po_number", "buyer", "tax_id", "quote", "currency", "total", "start", "terms")
REQUIRED = ("po_number", "buyer", "quote", "currency", "total", "start", "terms")

CATALOGUE = {
    "TLS-OV": "TLS certificate, organisation validated",
    "TLS-WILD": "TLS certificate, wildcard",
    "CODE-SIGN": "Code signing seat",
    "DEV-1K": "Device certificates, 1,000 devices",
    "DOC-SIGN": "Document signing seat",
    "PRIV-CA": "Private certificate authority",
}

LABELS = {
    "po_number": r"(?:purchase order (?:no|number)|po (?:number|no|ref)|order no|po_number|our po is|po)",
    "buyer": r"(?:buyer|ordered by|legal entity|invoice to|bill to|buyer_name)",
    "tax_id": r"(?:tax id|vat id|vat no|vat reg|buyer_tax_id)",
    "quote": r"(?:quote ref|your quote|quotation|quote_ref|against quote|under quote|quote)",
    "start": r"(?:start date|subscription start|service from|term_start|start|starting)",
    "terms": r"(?:payment terms|terms of payment|payment|pay_terms|terms)",
}
CURRENCY = {"$": "USD", "€": "EUR", "£": "GBP", "USD": "USD", "EUR": "EUR", "GBP": "GBP", "SEK": "SEK",
            "DOLLARS": "USD", "DOLLAR": "USD", "EUROS": "EUR", "EURO": "EUR", "POUNDS": "GBP"}
NUMBER = r"\d+(?:[., ]\d{3})*(?:[.,]\d{1,2})?(?!\d)"
MONTHS = {m: i for i, m in enumerate(
    "january february march april may june july august september october november december".split(), 1)}
UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen".split())}
TENS = {w: i * 10 for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
SUFFIX = {"limited": "ltd", "incorporated": "inc", "corporation": "corp", "company": "co"}


def number(raw: str) -> float | None:
    s = re.sub(r"[^\d.,]", "", raw).strip(".,")
    if not s:
        words = re.findall(r"[a-z]+", raw.lower())
        if not words or any(w not in UNITS and w not in TENS and w not in ("hundred", "and") for w in words):
            return None
        total = 0
        for w in words:
            total = total * 100 if w == "hundred" else total + UNITS.get(w, 0) + TENS.get(w, 0)
        return float(total)
    marks = [c for c in s if c in ".,"]
    if marks:
        last = max(s.rfind("."), s.rfind(","))
        decimals = len(s) - last - 1
        # one kind of mark in front of three digits groups thousands: 1.250 is 1,250
        if decimals == 3 and len(set(marks)) == 1:
            s = re.sub(r"[.,]", "", s)
        else:
            s = re.sub(r"[.,]", "", s[:last]) + "." + s[last + 1:]
    try:
        value = float(s)
    except ValueError:
        return None
    return value if value < 1e15 else None


def day(raw: str, currency: str | None) -> date | None:
    """03/04/2026 is read month first in a dollar order and day first in any other."""
    s = raw.strip().lower()
    try:
        if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", s):
            return date(int(m[1]), int(m[2]), int(m[3]))
        if m := re.fullmatch(r"(\d{1,2})([./])(\d{1,2})\2(\d{4})", s):
            a, b, y = int(m[1]), int(m[3]), int(m[4])
            month_first = b > 12 or (currency == "USD" and m[2] == "/" and a <= 12)
            return date(y, a, b) if month_first else date(y, b, a)
        if m := re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?(?: of)? ([a-z]+),? (\d{4})", s):
            return date(int(m[3]), MONTHS[m[2]], int(m[1]))
        if m := re.fullmatch(r"([a-z]+) (\d{1,2})(?:st|nd|rd|th)?,? (\d{4})", s):
            return date(int(m[3]), MONTHS[m[1]], int(m[2]))
    except (ValueError, KeyError):
        pass
    return None


def company(name: str) -> str:
    words = re.findall(r"\w+", name.lower())
    return " ".join(SUFFIX.get(w, w) for w in words)


def compact(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def po_key(raw: str) -> str:
    """4500 88121, 4500-88121 and 4500-88121 Rev 1 are one order."""
    return compact(re.sub(r"(?i)[ ,(-]*\b(rev(ision)?|copy|resent)\b.*$", "", raw))


def by_rules(text: str) -> dict:
    out: dict = {"lines": []}
    for f, label in LABELS.items():
        value = {
            "quote": r"(Q-\d{3,6}(?: rev\.? ?\d+)?)", "terms": r"((?:net )?\d{1,3}(?: days)?(?: net)?)",
            "start": r"(\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[./]\d{1,2}[./]\d{4}|\d{1,2} [A-Za-z]+ \d{4}|[A-Za-z]+ \d{1,2}, \d{4})",
            "po_number": r"([A-Z0-9][\w-]*\d[\w-]*(?: \d+)*(?: \(?(?:Rev|Copy)[ \w]*\)?)?)",
        }.get(f, r"([^\n]+?)")
        end = r"(?=\s{2,}|\s*\||\s*$|[.,;](?:\s|$))" if f in ("buyer", "tax_id") else ""
        if m := re.search(rf"(?im)(?:^|(?<=[\s|]))\b{label}\b\s*[:=]?\s*{value}{end}", text):
            out[f] = m[1].strip()
    # a company name may hold a dot or comma of its own, so a labelled line is taken whole
    if m := re.search(rf"(?im)^\s*{LABELS['buyer']}\s*[:=]\s*(.+?)\s*(?:\s{{2,}}|\||$)", text):
        out["buyer"] = m[1].strip()
    if m := re.search(rf"(?im)^[^\n]*\btotal\b[^\n\d]*?({NUMBER})", text):
        out["total"] = m[1]
    if m := re.search(r"\b(USD|EUR|GBP|SEK)\b|[$€£]", text):
        out["currency"] = m[0]
    skus = "|".join(map(re.escape, CATALOGUE))
    for m in re.finditer(rf"(?m)^[^\n]*\b({skus})\b[^\n]*$", text):
        whole, sku = m[0], m[1]
        if found := (re.search(rf"\b(\d[\d., ]*?) ?x {sku} at [$€£]?({NUMBER})", whole)
                     or re.search(rf"\|\s*({NUMBER})\s*\|\s*[$€£]?({NUMBER})\s*\|", whole)
                     or re.search(rf"qty=({NUMBER}); price=({NUMBER})", whole)):
            out["lines"].append({"sku": sku, "item": sku, "qty": found[1].strip(), "price": found[2]})
    return out


def stands_in(raw: str, text: str) -> bool:
    """Whole words and whole numbers only: 250 does not stand in 10,250.00, 8 not in -8 and five not in twenty-five."""
    raw, flat = " ".join(raw.split()).lower(), " ".join(text.split()).lower()
    if not raw:
        return False
    before = r"(?<!\w)(?<!\d[.,])(?<!-)(?<!-[$€£])" if raw[0].isalnum() else ""
    after = r"(?!\w|[.,]\d)" if raw[-1].isalnum() else ""
    after += r"(?!-\w)" if raw[-1].isalpha() else ""
    return re.search(before + re.escape(raw) + after, flat) is not None


def checked(raw: dict, text: str) -> tuple[dict, list[str]]:
    """Keeps only what stands word for word in the order and can be read as a value. Returns that and what was refused."""
    kept: dict = {"lines": []}
    refused = []
    currency = CURRENCY.get(str(raw.get("currency") or "").strip().upper())
    for f in FIELDS:
        v = raw.get(f)
        if v is None or v == "":
            continue
        v = str(v).strip()[:200]
        fine = stands_in(v, text)
        if f == "currency":
            fine = fine and v.upper() in CURRENCY
        elif f == "total":
            fine = fine and number(v) is not None
        elif f == "start":
            fine = fine and day(v, currency) is not None
        elif f == "terms":
            fine = fine and re.search(r"\d", v) is not None
        elif f == "quote":
            fine = fine and re.search(r"(?i)q-?\s*\d+", v) is not None
        elif f in ("po_number", "tax_id"):
            fine = fine and compact(v) != ""
        if fine:
            kept[f] = v
        else:
            refused.append(f"{f}: {v}")
    items = raw.get("lines")
    for item in (items if isinstance(items, list) else [])[:20]:
        if not isinstance(item, dict):
            continue
        v = {k: str(item.get(k) or "").strip()[:200] for k in ("sku", "item", "qty", "price")}
        words = set(re.findall(r"[a-z]{4,}", v["item"].lower()))
        known = set(re.findall(r"[a-z]{4,}", CATALOGUE.get(v["sku"], "").lower())) - {"certificate", "certificates", "seat"}
        right_item = v["item"] == v["sku"] or bool({w[:6] for w in words} & {w[:6] for w in known})
        if (v["sku"] in CATALOGUE and right_item and all(stands_in(v[k], text) for k in ("item", "qty", "price"))
                and number(v["qty"]) and number(v["price"]) is not None):
            kept["lines"].append(v)
        else:
            refused.append("line: " + " ".join(x for x in (v["qty"], v["item"], v["price"]) if x))
    return kept, refused


def values(kept: dict) -> dict:
    cur = CURRENCY.get(kept.get("currency", "").upper())
    quote = re.search(r"(?i)q-?\s*(\d+)(?:\s*rev\.?\s*(\d+))?", kept.get("quote", ""))
    terms = re.search(r"\d+", kept.get("terms", ""))
    start = day(kept["start"], cur) if "start" in kept else None
    return {
        "po_number": kept.get("po_number"), "buyer": kept.get("buyer"), "tax_id": kept.get("tax_id"),
        "quote": f"Q-{quote[1]}" if quote else None, "rev": int(quote[2]) if quote and quote[2] else None,
        "currency": cur, "total": number(kept["total"]) if "total" in kept else None,
        "start": start.isoformat() if start else None, "terms": int(terms[0]) if terms else None,
        "lines": [{"sku": x["sku"], "qty": number(x["qty"]), "price": number(x["price"])} for x in kept["lines"]],
    }


def missing(v: dict) -> list[str]:
    return [f for f in REQUIRED if v[f] is None] + ([] if v["lines"] else ["lines"])
