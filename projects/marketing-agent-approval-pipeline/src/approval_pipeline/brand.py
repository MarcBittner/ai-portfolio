"""Brand context for the fictional tenant, and the deterministic brand lint."""

import re

BRAND = {
    "name": "Fernhill Roasters",
    "voice": "plain, warm, specific; speak to the reader as 'you'",
    "banned": ["game-changing", "revolutionary", "cutting-edge", "unlock", "best-in-class", "synergy"],
    "replacements": {
        "game-changing": "useful",
        "revolutionary": "new",
        "cutting-edge": "modern",
        "unlock": "get",
        "best-in-class": "excellent",
        "synergy": "fit",
    },
    "cta": "Book a free tasting kit.",
    "max_words": 220,
    "max_title_chars": 60,
    "approved_percent_claims": ["20%"],
}

_PERCENT = re.compile(r"\b\d+(?:\.\d+)?%")


def lint(title: str, body: str, brand: dict = BRAND) -> list[str]:
    """Return human-readable violations; empty means the post may be saved or published."""
    out: list[str] = []
    low = body.lower()
    for word in brand["banned"]:
        if word in low:
            out.append(f"banned phrase '{word}'")
    if brand["cta"].lower() not in low:
        out.append("missing call to action")
    if len(body.split()) > brand["max_words"]:
        out.append(f"over {brand['max_words']} words")
    if len(title) > brand["max_title_chars"]:
        out.append(f"title over {brand['max_title_chars']} characters")
    for claim in _PERCENT.findall(body):
        if claim not in brand["approved_percent_claims"]:
            out.append(f"unapproved statistic '{claim}'")
    return out


def revise(body: str, brand: dict = BRAND) -> str:
    """Mechanical fixes only; anything else stays a violation for a human."""
    for word, repl in brand["replacements"].items():
        body = re.sub(re.escape(word), repl, body, flags=re.I)
    if brand["cta"].lower() not in body.lower():
        body = body.rstrip() + "\n\n" + brand["cta"]
    return body
