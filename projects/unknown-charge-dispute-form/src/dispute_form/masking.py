"""Swap private numbers for tags before the text reaches the AI; the table of tags stays here."""
import re

# Digit groups joined by a space, dash, dot or line break. A slash, comma or "$" ends a run.
RUN = re.compile(r"(?<![\w$,./-])\d+(?:(?:[ .\-]|[ \-]?\n[ ]?)\d+)*(?![\w])")
PHONE = re.compile(r"(?<![\w$])(?:\+?1[ .-]?)?(?:\(\d{3}\)[ .-]?|\d{3}[ .-]?)\d{3}[ .-]?\d{4}(?![\w])"
                   r"|(?<![\w$.-])\d{3}-\d{4}(?![\w-])")
TAX = re.compile(r"(?<![\w-])\d{3}-\d{2}-\d{4}(?![\w-])")
CARD_WORD = re.compile(r"\b(card|tarjeta)\b", re.I)
AFTER = {
    "TAX": re.compile(r"\b(?:ssn|social(?: security)?(?: number)?|tax id)\b\D{0,12}?(\d{9})(?!\d)", re.I),
    "ACCOUNT": re.compile(r"\b(?:account|acct|cuenta)\b[^\d\n]{0,12}?(\d{6,17})(?!\d)", re.I),
    "MEMBER": re.compile(r"\b(?:member|membership|socio)\b[^\d\n]{0,12}?(\d{5,10})(?!\d)", re.I),
}


def digits(text):
    return re.sub(r"\D", "", text)


def luhn_ok(number):
    total = 0
    for i, ch in enumerate(reversed(number)):
        n = int(ch) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def near(a, b):
    """True when a equals b or differs by one digit changed, missing or added."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i:] == b[i + 1:]


def _is_card(text, start, number, on_file):
    if not 13 <= len(number) <= 19:
        return False
    if any(near(number, card) for card in on_file) or luhn_ok(number):
        return True
    return bool(CARD_WORD.search(text[max(0, start - 30):start]))


def find(text, accounts, member_number):
    """Return (start, end, kind) for every private number, first match wins."""
    cards = [a["card"] for a in accounts if a.get("card")]
    numbers = [a["number"] for a in accounts]
    spans = []

    def add(start, end, kind):
        if all(end <= s or start >= e for s, e, _ in spans):
            spans.append((start, end, kind))

    for m in RUN.finditer(text):
        if _is_card(text, m.start(), digits(m.group()), cards):
            add(m.start(), m.end(), "CARD")
    for m in TAX.finditer(text):
        add(m.start(), m.end(), "TAX")
    for m in RUN.finditer(text):
        number = digits(m.group())
        if number == member_number:
            add(m.start(), m.end(), "MEMBER")
        elif len(number) >= 8 and any(near(number, n) for n in numbers):
            add(m.start(), m.end(), "ACCOUNT")
    for kind, rx in AFTER.items():
        for m in rx.finditer(text):
            add(m.start(1), m.end(1), kind)
    for m in PHONE.finditer(text):
        add(m.start(), m.end(), "PHONE")
    return sorted(spans)


def mask(text, accounts, member_number):
    """Return the masked text and the table {tag: original}."""
    out, last, tags = [], 0, {}
    for start, end, kind in find(text, accounts, member_number):
        value = text[start:end]
        if value not in tags:
            tags[value] = f"[{kind}-{1 + sum(t.startswith(f'[{kind}-') for t in tags.values())}]"
        out += [text[last:start], tags[value]]
        last = end
    out.append(text[last:])
    return "".join(out), {tag: value for value, tag in tags.items()}


def unmask(text, table):
    for tag, value in table.items():
        text = text.replace(tag, value)
    return text
