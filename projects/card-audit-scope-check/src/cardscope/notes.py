"""Finds card numbers in free text. Our own code: length, known beginning and check digit (Luhn).

What cannot be decided is handed to a person ("ask"), never dropped without a word.
"""

import re

# Beginnings and lengths. 999999 is our invented brand for the made-up numbers in this data.
BRANDS = [
    ("Visa", r"4", (16, 19)),
    ("Mastercard", r"5[1-5]|2(22[1-9]|2[3-9]\d|[3-6]\d\d|7[01]\d|720)", (16,)),
    ("American Express", r"3[47]", (15,)),
    ("Discover", r"6011|65|64[4-9]", (16, 17, 18, 19)),
    ("Diners Club", r"30[0-5]|36|38", (14,)),
    ("JCB", r"35(2[89]|[3-8]\d)", (16, 17, 18, 19)),
    ("UnionPay", r"62", (16, 17, 18, 19)),
    ("made-up test brand", r"999999", (16,)),
]
# Test numbers that payment companies publish. They are no cards.
TEST_NUMBERS = {
    "4242424242424242",
    "4000056655665556",
    "4111111111111111",
    "4012888888881881",
    "5555555555554444",
    "2223003122003222",
    "5200828282828210",
    "5105105105105100",
    "378282246310005",
    "371449635398431",
    "6011111111111117",
    "6011000990139424",
    "3056930009020004",
    "36227206271667",
    "3566002020360505",
    "6200000000000005",
}
RUN = re.compile(r"(?<![\dA-Za-z])\d+(?:(?:[ .\-]|[ \-]?\r?\n[ ]?)\d+)*(?![\d])")
NOT_A_CARD_WORDS = re.compile(r"\b(serial|s/n|sn|tracking|track|carton|model|part|order|po|invoice|ref|barcode|meter|licen[cs]e|permit|claim|ticket)\b[^\d]{0,14}$", re.I)
CARD_WORDS = re.compile(r"\b(card|cc|visa|mastercard|master card|amex|discover|exp|cvv|cvc|deposit|paid|payment|charge)", re.I)


def luhn(number):
    total = 0
    for i, ch in enumerate(reversed(number)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def brand(number):
    for name, start, lengths in BRANDS:
        if len(number) in lengths and re.match(start, number):
            return name
    return None


def _judge(number, before, text):
    known = brand(number)
    good = luhn(number)
    serial = NOT_A_CARD_WORDS.search(before)
    if known and good:
        if number in TEST_NUMBERS:
            return None
        if serial:
            return ("ask", f"Passes the check digit and begins like a card, but is written as a {serial.group(1).lower()} number.")
        return ("card", f"{len(number)} digits, {known} beginning, check digit fits.")
    if serial or not CARD_WORDS.search(text):
        return None
    if known:
        return ("ask", "Begins like a card and stands beside card words, but the check digit does not fit. A typing error?")
    if good and CARD_WORDS.search(before[-25:]):
        return ("ask", "Passes the check digit and stands beside card words, but the beginning is of no brand in our table.")
    return None


def find(text):
    """[{last4, verdict, why, start, end}] for one piece of text."""
    found = []
    for run in RUN.finditer(text):
        groups = [(m.group(), run.start() + m.start(), run.start() + m.end()) for m in re.finditer(r"\d+", run.group())]
        i = 0
        while i < len(groups):
            hit = None
            number = ""
            # Every window of whole digit groups from here: a date typed after the number must not hide it.
            for j in range(i, len(groups)):
                number += groups[j][0]
                if len(number) > 19:
                    break
                if len(number) >= 14:
                    verdict = _judge(number, text[max(0, groups[i][1] - 30) : groups[i][1]], text)
                    if verdict and (hit is None or verdict[0] == "card" or hit[0] != "card"):
                        hit = (*verdict, j, number)
            if hit:
                verdict, why, j, number = hit
                found.append({"last4": number[-4:], "verdict": verdict, "why": why, "start": groups[i][1], "end": groups[j][2]})
                i = j + 1
            else:
                i += 1
    return found


LONG = re.compile(r"\d(?:(?:[ .\-]|[ \-]?\r?\n[ ]?)?\d){7,}")


def mask(text):
    """Any long run of digits is shown as its last four only, whether or not it is a card."""
    return LONG.sub(lambda m: "•••• " + re.sub(r"\D", "", m.group())[-4:], text)
