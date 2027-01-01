"""The three checks of one answer. Numbers and units are read and compared by code."""

import re

_UNITS = [
    ("nm", r"(?:n\s?[·.\-]?\s?m\b|newton[\s\-]?met(?:er|re)s?)"),
    ("bar", r"bar\b"),
    ("mm", r"(?:mm\b|millimet(?:er|re)s?)"),
    ("kg", r"(?:kg\b|kilograms?)"),
    ("minute", r"(?:minutes?\b|mins?\b)"),
    ("percent", r"(?:percent\b|%)"),
    ("case", r"cases?\b"),
]
_WORDS = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
          "eight": "8", "nine": "9", "ten": "10", "twelve": "12"}
_QUANTITY = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)[\s\-]*(" + "|".join(f"(?P<{n}>{p})" for n, p in _UNITS) + ")", re.IGNORECASE)
_CODE = re.compile(r"\b[A-Z]{1,3}-?\d{1,3}\b")


def _plain(text: str) -> str:
    text = text.lower().replace("**", "").replace("*", "")
    return re.sub(r"\b(" + "|".join(_WORDS) + r")\b", lambda m: _WORDS[m[1]], text)


def quantities(text: str) -> set[str]:
    found = set()
    for m in _QUANTITY.finditer(_plain(text)):
        unit = next(n for n, _ in _UNITS if m.group(n))
        found.add(f"{float(m.group(1).replace(',', '')):g} {unit}")
    return found


def says(answer: str, wanted: str) -> bool:
    """A wanted fact is a quantity ("28 Nm") or words."""
    asked = quantities(wanted)
    if asked:
        return asked <= quantities(answer)
    return _plain(wanted) in _plain(answer)


def check(question: str, answer: str, passages: list[dict], expect: dict) -> dict:
    """passages: [{"page": int, "pages": [int], "text": str}]. expect: page, must, must_not."""
    pages = {p for x in passages for p in x.get("pages", [x["page"]])}
    source = " ".join([question, *(x["text"] for x in passages)])
    invented = sorted(quantities(answer) - quantities(source))
    invented += sorted(set(_CODE.findall(answer)) - set(_CODE.findall(source)))
    missing = [alts[0] for alts in expect["must"] if not any(says(answer, a) for a in alts)]
    wrong = [w for w in expect["must_not"] if says(answer, w)]
    found = not expect["page"] or expect["page"] in pages  # no page: the manual does not cover it
    return {
        "search": {"ok": found, "why": "" if found else f"page {expect['page']} was not among the pages found"},
        "grounding": {"ok": not invented,
                      "why": f"says {', '.join(invented)}, which its pages do not" if invented else ""},
        "answer": {"ok": not missing and not wrong,
                   "why": "; ".join(([f"does not say: {', '.join(missing)}"] if missing else [])
                                    + ([f"says the outdated or wrong: {', '.join(wrong)}"] if wrong else []))},
    }
