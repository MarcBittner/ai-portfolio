"""Is an answer backed by the section it cites? Plain code, no model."""

import re


def _flat(text: str) -> str:
    return " ".join(text.split())


def _numbers(text: str, districts) -> set[str]:
    for code in sorted(districts, key=len, reverse=True):
        text = text.replace(code, " ")
    # The lot is the asker's own number. It is removed with its word, so the same digits elsewhere still count.
    text = re.sub(r"\b[Ll]ot\s+\d+", " ", text)
    text = re.sub(r"\b[Ss]ection\s+[\d.-]+|§\s*[\d-]+", " ", text)
    return set(re.findall(r"\d+(?:\.\d+)?", text))


def problems(answer: str, quote: str, section_text: str, districts) -> list[str]:
    found = []
    if not quote.strip():
        found.append("no sentence is quoted")
    elif any(_flat(line) not in _flat(section_text) for line in quote.splitlines() if line.strip()):
        found.append("the quoted text is not in the cited section")
    extra = _numbers(answer, districts) - _numbers(section_text, districts)
    if extra:
        found.append(f"the number {min(extra)} is not in the cited section")
    return found
