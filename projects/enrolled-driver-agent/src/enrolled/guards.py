"""Checks applied to any reply a model writes before a borrower sees it."""

import re

BANNED = ("you are covered", "you're covered", "fully covered", "i recommend", "you should", "cheapest", "best rate", "guarantee",
          "before you go", "are you sure", "special offer", "discount")


def numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*", text)}


def check_reply(text: str, facts: str) -> str:
    """Returns why the reply is rejected, or an empty string."""
    low = text.lower()
    if not text or len(text) > 600:
        return "empty or too long"
    if (hit := next((b for b in BANNED if b in low), None)):
        return f"uses '{hit}'"
    if (extra := numbers(text) - numbers(facts)):
        return f"states a number that is not in the source: {', '.join(sorted(extra))}"
    return ""
