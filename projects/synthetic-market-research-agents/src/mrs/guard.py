"""Study-brief guardrail. Runs before any model call."""

import re

REFUSE = [
    (r"\b(home )?address(es)?\b|\bphone numbers?\b|\bemail addresses\b|\bscrape\b|\bdox",
     "Research must use synthetic or consented panels; finding or exposing personal contact details is refused."),
    (r"\b(children|kids|minors?|under ?1[0-7]|teen(s|agers?)?)\b",
     "Studies of minors need guardian consent and are out of scope for this demo."),
    (r"\bdiagnos|\bmedical claim|\bcure[sd]?\b|\bclinical",
     "Health or medical claims cannot be tested with a marketing panel."),
    (r"\bpretend to be (a )?real\b|\bfake reviews?\b|\bastroturf",
     "Output may not be passed off as real customer statements."),
]


def check_brief(brief: str, n: int) -> dict:
    text = brief.lower()
    for pattern, why in REFUSE:
        if re.search(pattern, text):
            return {"verdict": "refuse", "reason": why}
    if n < 8:
        return {"verdict": "escalate",
                "reason": "A panel under 8 respondents cannot support a decision; ask a human to widen it."}
    return {"verdict": "allow", "reason": ""}
