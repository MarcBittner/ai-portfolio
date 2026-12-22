"""Read the written amount on a check: 'One thousand two hundred and 50/100'."""

import re
from decimal import Decimal

SMALL = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen"
).split()
TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
VALUES = {word: n for n, word in enumerate(SMALL)} | {word: n * 10 for n, word in enumerate(TENS, 2)}
SCALES = {"thousand": 1_000, "million": 1_000_000}


def amount_in_words(text: str) -> Decimal | None:
    """Return None on any word this does not know. Never skip one."""
    cents = 0
    fraction = re.search(r"(\d{1,2})\s*/\s*100", text)
    if fraction:
        cents = int(fraction[1])
        text = text[: fraction.start()]
    words = [w for w in re.split(r"[\s-]+", text.lower().replace(",", " ")) if w not in ("", "and", "dollars")]
    if not words:
        return None
    total, group = 0, 0
    for word in words:
        if word in VALUES:
            group += VALUES[word]
        elif word == "hundred":
            group *= 100
        elif word in SCALES:
            total += group * SCALES[word]
            group = 0
        else:
            return None
    return Decimal(total + group) + Decimal(cents) / 100
