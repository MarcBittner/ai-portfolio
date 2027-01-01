"""The three checks, by code: SEARCH, GROUNDING and ANSWER. Each returns (passed, reason)."""

import re

from .answer import UNKNOWN

NUMBER_WORDS = {w: str(i) for i, w in enumerate(
    ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"])}
UNITS = {"n·m": "N·m", "nm": "N·m", "newton metre": "N·m", "newton meter": "N·m", "bar": "bar", "mm": "mm",
         "°c": "°C", "second": "s", "s": "s", "minute": "min", "min": "min", "hour": "h", "year": "year",
         "kg": "kg", "g": "g", "hz": "Hz", "percent": "%", "%": "%", "kw": "kW"}
QUANTITY = re.compile(r"(?<![\w.-])(-?\d+(?:\.\d+)?)\s*(" + "|".join(
    re.escape(u) for u in sorted(UNITS, key=len, reverse=True)) + r")(?:e?s)?(?![a-z])")
# Safety words an answer may only use when its own passages do.
SAFETY_WORDS = {"lock out": r"lock(?:s|ed|ing)?[ -]?out", "gloves": r"glove", "bleed": r"bleed",
                "padlock": r"padlock", "service block": r"service block", "goggles": r"goggle"}


def plain(text):
    """Lower case, number words as digits, page citations and step numbers taken out."""
    text = text.lower().replace("\u00a0", " ")
    text = re.sub(r"\(\s*pp?\.[^)]*\)|\[p\.[^\]]*\]", " ", text)
    text = re.sub(r"(?m)^\s*\d+\.\s", " ", text)
    text = re.sub(r"\b(" + "|".join(NUMBER_WORDS) + r")\b(?=\s+(?:newton|year|minute|second|hour))",
                  lambda m: NUMBER_WORDS[m[1]], text)
    return text


def quantities(text):
    return {(m[1], UNITS[m[2]]) for m in QUANTITY.finditer(plain(text))}


def bare_numbers(text):
    return set(re.findall(r"(?<![\d.])\d+(?:\.\d+)?(?![\d]|\.\d)", plain(text)))


def says(text, wording):
    wanted = quantities(wording)
    if wanted:
        return wanted <= quantities(text)
    return wording.lower().replace("-", " ") in plain(text).replace("-", " ")


def cited_pages(text):
    found = set()
    for inside in re.findall(r"\(\s*pp?\.([^)]*)\)", text.lower()):
        for a, b in re.findall(r"(\d+)(?:\s*-\s*(\d+))?", inside):
            found.update(range(int(a), int(b or a) + 1))
    return found


def search_check(page, passages):
    got = sorted({p for c in passages for p in c["pages"]})
    if not page:
        return False, "The manual this version reads has no page for this question."
    if page in got:
        return True, f"Page {page} was among the pages found."
    return False, f"Page {page} was not found. Found pages {', '.join(map(str, got)) or 'none'}."


def grounding_check(text, passages):
    if text.strip() == UNKNOWN:
        return True, "It says it does not know."
    source = "\n".join(c["text"] for c in passages)
    problems = [f"{v} {u}" for v, u in sorted(quantities(text) - quantities(source))]
    if not problems:
        # Step numbers count as on the page: an answer may say where its extract broke off.
        problems = sorted(bare_numbers(text) - set(re.findall(r"\d+(?:\.\d+)?", source + plain(source))))
    low, seen = plain(text), plain(source)
    problems += [name for name, pattern in SAFETY_WORDS.items()
                 if re.search(pattern, low) and not re.search(pattern, seen)]
    stray = cited_pages(text) - {p for c in passages for p in c["pages"]}
    problems += [f"page {p}" for p in sorted(stray)]
    if problems:
        return False, f"Says what its pages do not: {', '.join(problems)}."
    return True, "Every number, safety word and page it names is on the pages it was given."


def answer_check(text, question):
    missing = [fact[0] for fact in question["must"] if not any(says(text, wording) for wording in fact)]
    wrong = [w for w in question["never"] if says(text, w)]
    if wrong:
        return False, f"Says {', '.join(wrong)}, which is wrong in the new edition."
    if missing:
        return False, f"Leaves out: {', '.join(missing)}."
    return True, "Every needed fact is there."
