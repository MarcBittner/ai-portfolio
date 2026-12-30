"""Code decides whether a drafted finding is supported. The model only proposes."""
import calendar
import datetime as dt
import re

SUPPORTED, REVIEW, REJECTED = "supported", "review", "rejected"
LOW_OCR = 0.8
MONTHS = {m: i for i, m in enumerate(calendar.month_name) if m}


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def numbers(s: str) -> list[float]:
    return [float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", s)]


def number_before(text: str, unit: str) -> float | None:
    m = re.search(rf"(\d[\d,]*(?:\.\d+)?)\)?\s*{unit}", text, re.IGNORECASE)
    return float(m.group(1).replace(",", "")) if m else None


def parse_date(s: str) -> dt.date | None:
    m = re.search(rf"({'|'.join(MONTHS)}) (\d{{1,2}}), (\d{{4}})", s)
    if not m:
        return None
    try:
        return dt.date(int(m[3]), MONTHS[m[1]], int(m[2]))
    except ValueError:
        return None


def add_months(d: dt.date, n: int) -> dt.date:
    y, m = divmod(d.month - 1 + n, 12)
    y, m = d.year + y, m + 1
    return dt.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def show_date(d: dt.date) -> str:
    return f"{calendar.month_name[d.month]} {d.day}, {d.year}"


def locate(cite: dict, docs: dict) -> dict | None:
    q = norm(cite.get("quote", ""))
    if len(q) < 6:
        return None
    for i, (page, text, conf) in enumerate(docs.get(cite.get("doc"), {}).get("lines", [])):
        if q in norm(text):
            return {"doc": cite["doc"], "line": i, "page": page, "text": text, "ocr": conf}
    return None


def _compute(f: dict, ev: list[dict]) -> tuple[bool, str]:
    rule, value, quotes = f["rule"], str(f.get("value", "")), [c["quote"] for c in f["cites"]]
    if rule == "quoted":
        stated = numbers(value)
        if not stated:
            return False, "The finding states no number to compare with its quote."
        if not set(stated) <= set(numbers(quotes[0])):
            return False, f"The quote does not contain {value}."
        return True, f"{value} stands in the quoted words."
    if rule == "add_months":
        start, months = parse_date(quotes[0]), number_before(quotes[0], "month")
        if not start or not months:
            return False, "The quote holds no start date and month count, so code cannot compute the date."
        want = show_date(add_months(start, int(months)))
        return norm(value) == norm(want), f"Code computes {show_date(start)} + {int(months)} months = {want}."
    if rule == "rent_year":
        acres = number_before(quotes[0], "acres")
        rate = re.search(r"\$([\d,.]+) per acre", quotes[-1])
        step = re.search(r"([\d.]+)%", quotes[-1])
        year = f.get("year")
        if not (acres and rate and step and year):
            return False, "The quotes hold no acres, rate and yearly rise, so code cannot compute the rent."
        want = round(acres * float(rate[1].replace(",", "")) * (1 + float(step[1]) / 100) ** (year - 1))
        return numbers(value) == [want], (f"Code computes {acres:g} acres x ${rate[1]} x (1 + {step[1]}%)^{year - 1} "
                                          f"= ${want:,}.")
    if rule in ("at_least", "at_most"):
        have, limit = (number_before(e["text"], f["unit"]) for e in (ev[0], ev[-1]))
        if len(quotes) < 2 or have is None or limit is None:
            return False, "Both a design figure and a permit limit must be cited."
        ok = have >= limit if rule == "at_least" else have <= limit
        truth = "meets" if ok else ("fails" if rule == "at_least" else "exceeds")
        sign = ">=" if rule == "at_least" else "<="
        return value == truth, (f"Code compares design {have:g} {sign} limit {limit:g} {f['unit']}: "
                                f"{'true' if ok else 'false'}.")
    return False, "Unknown rule."


def other_amounts(topic: str, value: str, ev: list[dict], docs: dict) -> list[dict]:
    """Lines in any document on the same topic that state a different amount of money."""
    out = []
    for key, d in docs.items():
        for i, (page, text, conf) in enumerate(d["lines"]):
            money = [float(x.replace(",", "")) for x in re.findall(r"\$(\d[\d,]*)", text)]
            cited = any(e["doc"] == key and e["line"] == i for e in ev)
            if topic in text.lower() and money and not cited and not set(numbers(value)) & set(money):
                out.append({"doc": key, "line": i, "page": page, "text": text, "ocr": conf})
    return out


def verify(f: dict, docs: dict) -> dict:
    ev, reasons = [], []
    for c in f.get("cites", []):
        hit = locate(c, docs)
        if hit:
            ev.append(hit)
        else:
            where = docs.get(c.get("doc"), {}).get("title", c.get("doc"))
            reasons.append(f"Quote not found in {where}: \u201c{c.get('quote', '')}\u201d.")
    if not f.get("cites"):
        reasons.append("No source is cited.")
    if reasons:
        return {"verdict": REJECTED, "reasons": reasons, "evidence": ev}
    ok, why = _compute(f, ev)
    if not ok and not why:
        return {"verdict": REJECTED, "reasons": [why], "evidence": ev}
    verdict, reasons = SUPPORTED, [why]
    for e in ev:
        if e["ocr"] < LOW_OCR:
            verdict = REVIEW
            reasons.append(f"The scan is poor on page {e['page']} (read confidence {e['ocr']:.0%}). Check the original.")
    if f.get("topic"):
        for other in other_amounts(f["topic"], str(f["value"]), ev, docs):
            verdict = REVIEW
            reasons.append(f"Another document states a different amount: {docs[other['doc']]['title']}, "
                           f"page {other['page']}.")
            ev.append(other)
    return {"verdict": verdict, "reasons": reasons, "evidence": ev}
