"""Version one of the plain route: a lookup or a text rule for each step. None means "I cannot tell, give it to the clerk"."""
import re
from datetime import date

from .client import ACCOUNTS, ITEM, ITEMS, SHARED_MAILBOXES, STEPS

NUMBER_WORDS = {w: n for n, w in enumerate(
    ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"])}
MONTH_NAMES = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"], 1)}
MONTH_NAMES |= {m[:3]: i for m, i in MONTH_NAMES.items()}
LABEL = re.compile(r"\b(?:P\.?\s?O\.?|purchase order|order number|order no)(?:\s*(?:no\.?|number))?\s*[:#]?\s*"
                   r"([A-Z]{0,4}[-/]?\d[\w/-]*)", re.IGNORECASE)
NUMERIC_DATE = re.compile(r"(?<![\w/.-])(\d{1,2})[/.](\d{1,2})(?:[/.](\d{4}|\d{2}))?(?![\w/])")
WRITTEN_DATE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(MONTH_NAMES) + r")\b(?:\s+(\d{4}))?", re.IGNORECASE)
LOOSE_DATE = re.compile(r"\b(today|tomorrow|tonight|weeks?|months?|(?:mon|tues|wednes|thurs|fri|satur|sun)days?|end of)\b",
                        re.IGNORECASE)
CODE = re.compile(r"\b(" + "|".join(sorted({i["code"].split("-")[0] for i in ITEMS})) + r")[- ]?(\d{2,4})\b", re.IGNORECASE)
NOUN = re.compile(r"\b(" + "|".join(sorted({i["name"].split()[-1] for i in ITEMS})) + r")s?\b", re.IGNORECASE)
SIZE = re.compile(r"\b\d+\s*(?:mm)?\s*to\s*\d+\s*mm\b|\b\d+\s*mm\b|\b\d/\d\s*(?:inch|in\b|\")", re.IGNORECASE)
AMOUNT = re.compile(r"(?<![\w/.-])(\d{1,5}|" + "|".join(NUMBER_WORDS) + r")(?![\w/-])\s*"
                    r"(box(?:es)?|packs?|bags?|x\b|pcs|pieces|off\b)?", re.IGNORECASE)
ODD_AMOUNT = re.compile(r"\b(dozen|half|couple|few|some|pair|packs?|bags?)\b", re.IGNORECASE)
FAR = 120  # days: a delivery date further away is more likely misread than meant


def customer(mail: dict) -> tuple[str | None, str]:
    sender = mail["from"].strip().lower()
    for a in ACCOUNTS:
        if sender in a["contacts"]:
            return a["id"], "sender is a contact on this account"
    domain = sender.rpartition("@")[2]
    if domain in SHARED_MAILBOXES:
        return None, "private mailbox, not on file"
    hits = [a["id"] for a in ACCOUNTS if any(c.endswith("@" + domain) for c in a["contacts"])]
    if len(hits) == 1:
        return hits[0], "only account with this mail domain"
    return None, f"{len(hits)} accounts share this mail domain" if hits else "sender is not on file"


def po(mail: dict) -> tuple[str | None, str]:
    found = list(dict.fromkeys(m.rstrip("-/").upper() for m in LABEL.findall(mail["body"])))
    if len(found) == 1:
        return found[0], "one number after an order label"
    return None, f"{len(found)} numbers after an order label" if found else "no number after an order label"


def order_lines(body: str) -> list[str]:
    """The parts of the mail that ask for something, with order numbers and dates taken out."""
    sizes = SIZE.sub(lambda m: m[0].replace("/", "\u2044"), LABEL.sub(" ", body))  # 1/2 inch is no date
    text = NUMERIC_DATE.sub(" ", WRITTEN_DATE.sub(" ", sizes)).replace("\u2044", "/")
    parts = re.split(r"\n|;|\band\b|,|\?", text)
    return [p for p in parts if CODE.search(p) or NOUN.search(p)
            or any(m[2] and not m[2].lower().startswith("off") for m in AMOUNT.finditer(SIZE.sub(" ", p)))]


def written_codes(mail: dict) -> list[str | None]:
    """One entry per order line: the catalogue code as written, or None when the line has no known code."""
    out = []
    for line in order_lines(mail["body"]):
        codes = {f"{m[1].upper()}-{m[2]}" for m in CODE.finditer(line)}
        code = codes.pop() if len(codes) == 1 else None
        out.append(code if code in ITEM else None)
    return out


def item(mail: dict, account: str | None, rules: list[dict]) -> tuple[list[str] | None, str]:
    codes = written_codes(mail)
    if not codes:
        return None, "no order line found"
    if None in codes:
        return None, "a line has no catalogue code"
    return apply_item_rules(codes, codes, account, rules, "every line has a catalogue code")


def apply_item_rules(values: list[str], written: list[str | None], account: str | None, rules: list[dict],
                     why: str) -> tuple[list[str] | None, str]:
    """A customer's own rule beats one for everybody. It acts on the code the customer wrote."""
    out = []
    for i, value in enumerate(values):
        match = [r for r in rules if r["kind"] == "item" and i < len(written) and written[i] == r["written"] == value
                 and r["customer"] in (None, account)]
        match.sort(key=lambda r: r["customer"] is None)
        if match and match[0]["enter"] == "ask":
            return None, f"your rule: ask the clerk about {value}"
        if match:
            why = f"your rule: {value} means {match[0]['enter']}"
            value = match[0]["enter"]
        out.append(value)
    return out, why


def quantity(mail: dict, items: list[str] | None) -> tuple[list[int] | None, str]:
    """Pieces per line. Boxes are multiplied by the box size of the item already settled."""
    lines = order_lines(mail["body"])
    if not lines:
        return None, "no order line found"
    out = []
    for i, line in enumerate(lines):
        if ODD_AMOUNT.search(line):
            return None, "an amount that is no plain count"
        rest = SIZE.sub(" ", CODE.sub(" ", line))
        found = [m for m in AMOUNT.finditer(rest)]
        if len(found) != 1:
            return None, f"{len(found)} amounts on one line"
        n = int(found[0][1]) if found[0][1].isdigit() else NUMBER_WORDS[found[0][1].lower()]
        if (found[0][2] or "").lower().startswith("box"):
            if not items or len(items) != len(lines):
                return None, "boxes, but the item is not settled"
            n *= ITEM[items[i]]["box"]
        if n < 1:
            return None, "no amount above zero"
        out.append(n)
    return out, "one plain count on every line"


def month_first(account: str | None, rules: list[dict]) -> str | None:
    match = [r for r in rules if r["kind"] == "date" and r["customer"] in (None, account)]
    match.sort(key=lambda r: r["customer"] is None)
    return match[0]["enter"] if match else None


def resolve(day: int, month: int, year: int | None, received: date) -> date | None:
    """The next such date on or after the day the mail came; None when impossible, past or too far away."""
    for y in ([year + 2000 if year < 100 else year] if year else [received.year, received.year + 1]):
        try:
            d = date(y, month, day)
        except ValueError:
            continue
        if 0 <= (d - received).days <= FAR:
            return d
    return None


def delivery(mail: dict, account: str | None, rules: list[dict]) -> tuple[str | None, str]:
    body, received = SIZE.sub(" ", LABEL.sub(" ", mail["body"])), date.fromisoformat(mail["received"])
    habit = month_first(account, rules)
    found, why = set(), "a full date in the mail"
    for m in WRITTEN_DATE.finditer(body):
        found.add(resolve(int(m[1]), MONTH_NAMES[m[2].lower()], int(m[3]) if m[3] else None, received))
    for m in NUMERIC_DATE.finditer(body):
        a, b, year = int(m[1]), int(m[2]), int(m[3]) if m[3] else None
        if habit == "ask" and a != b and resolve(a, b, year, received) and resolve(b, a, year, received):
            return None, "your rule: ask when a date reads both ways"
        if habit == "month_first":
            a, b, why = b, a, "your rule: month first"
        found.add(resolve(a, b, year, received))
    if len(found) == 1:
        d = found.pop()
        return (d.isoformat(), why) if d else (None, f"not a date in the next {FAR} days")
    if found:
        return None, f"{len(found)} dates in the mail"
    if LOOSE_DATE.search(body):
        return None, "a date in words"
    return "none", "no date in the mail"


def one(step: str, mail: dict, account: str | None, items: list[str] | None, rules: list[dict]) -> tuple:
    """One step, given the account and items already settled."""
    if step == "customer":
        return customer(mail)
    if step == "po":
        return po(mail)
    if step == "item":
        return item(mail, account, rules)
    if step == "quantity":
        return quantity(mail, items)
    return delivery(mail, account, rules)


def read(mail: dict, rules: list[dict], settled: dict | None = None) -> dict[str, tuple]:
    """All five steps. A later step uses the settled answer of an earlier one where there is one."""
    account = settled["customer"] if settled else customer(mail)[0]
    items = settled["item"] if settled else item(mail, account, rules)[0]
    return {s: one(s, mail, account, items, rules) for s in STEPS}
