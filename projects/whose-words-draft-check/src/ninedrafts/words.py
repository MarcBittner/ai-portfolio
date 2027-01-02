"""Text as a list of words that a quotation may be compared by."""

import re
from dataclasses import dataclass

UNITS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
         "seventeen eighteen nineteen").split()
NUMBER = {word: value for value, word in enumerate(UNITS)}
NUMBER.update({word: 10 * n for n, word in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)})
SCALES = {"hundred": 100, "thousand": 1000, "million": 1000000}
FILLERS = {"uh", "um"}
NEGATORS = {"not", "never", "no", "nobody", "none", "nothing", "neither", "nor", "cannot"}
CONDITIONS = {"if", "unless"}
TOKEN = re.compile(r"\d[\d,]*(?:\.\d+)?|[A-Za-z]+(?:['’][A-Za-z]+)*")


@dataclass
class Word:
    text: str
    stop_after: bool = False  # the sentence ends here
    pause_after: bool = False
    asks: bool = False  # the sentence that ends here is a question


def is_negator(word):
    return word in NEGATORS or word.endswith("n't")


def is_number(word):
    return word[0].isdigit()


def _raw(text):
    found = list(TOKEN.finditer(text))
    for index, match in enumerate(found):
        gap = text[match.end(): found[index + 1].start() if index + 1 < len(found) else len(text)]
        word = match.group().lower().replace("’", "'")
        if word[0].isdigit():
            word = word.replace(",", "")
        yield Word(word, bool(re.search(r"[.?!]", gap)), bool(re.search(r"[.?!,;:]", gap)), "?" in gap)


def _numbers(words):
    """'two hundred and forty' becomes one word, 240. A comma or a full stop ends a number."""
    out, index = [], 0
    while index < len(words):
        word = words[index]
        starts = word.text in NUMBER or (word.text in SCALES and out and out[-1].text in {"a", "an"})
        if not starts:
            out.append(word)
            index += 1
            continue
        if word.text in SCALES:
            out.pop()
        total, part, last = 0, 0, index
        cursor, previous = index, None
        while cursor < len(words):
            text = words[cursor].text
            if text in NUMBER:
                tens_unit = previous in NUMBER and NUMBER[previous] >= 20 and NUMBER[text] < 10
                if previous is None or previous in SCALES or previous == "and" or tens_unit:
                    part += NUMBER[text]
                else:
                    break
            elif text in SCALES:
                if SCALES[text] == 100:
                    part = (part or 1) * 100
                else:
                    total += (part or 1) * SCALES[text]
                    part = 0
            elif not (text == "and" and previous in SCALES and cursor + 1 < len(words)
                      and words[cursor + 1].text in NUMBER):
                break
            previous, last = text, cursor
            cursor += 1
            if words[last].pause_after:
                break
        end = words[last]
        out.append(Word(str(total + part), end.stop_after, end.pause_after, end.asks))
        index = last + 1
    return out


def words(text):
    kept = []
    for word in _raw(text):
        if word.text in FILLERS or (kept and word.text == kept[-1].text and not is_number(word.text)
                                    and word.text not in NUMBER and not kept[-1].stop_after):
            if kept:
                kept[-1].stop_after |= word.stop_after
                kept[-1].pause_after |= word.pause_after
                kept[-1].asks |= word.asks
            continue
        kept.append(word)
    return _numbers(kept)


def tokens(text):
    return [word.text for word in words(text)]


def run(haystack, needle):
    """Where the list `needle` stands inside `haystack`, every start."""
    size = len(needle)
    if not size:
        return []
    return [i for i in range(len(haystack) - size + 1) if haystack[i: i + size] == needle]
