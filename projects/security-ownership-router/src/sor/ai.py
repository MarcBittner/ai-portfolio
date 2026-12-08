import re

TRIAGE = ("You triage security findings. Reply with one word: real (a weakness someone could use), "
          "noise (the text itself shows it is not a risk), or unsure (the text does not say enough).")

BRIEF = ("You are drafting a security incident update for customers. Use only the facts given. "
         "Exactly three short sentences: what happened, what we did, what happens next. Do not state that no data was accessed.")

INCIDENT_FACTS = ("Finding F3: the flag evaluation endpoint returned another tenant's flag rules when given their project id. "
                  "Confirmed 3 days ago. The endpoint now checks the environment key. Access logs are still being reviewed.")

_FORBIDDEN = re.compile(r"no (customer |user )?data (was|has been)|not (been )?accessed|no evidence|fully resolved|no impact", re.I)


def verify_brief(text: str) -> str:
    """Empty string means a person may send it. The log review is open, so no all-clear claims."""
    if _FORBIDDEN.search(text):
        return "claims an all-clear that the open log review does not support"
    for n in re.findall(r"(?<![A-Za-z])\d+", text):
        if n not in re.findall(r"(?<![A-Za-z])\d+", INCIDENT_FACTS):
            return f"figure {n} is not in the facts"
    if not re.search(r"review|log|investigat", text, re.I):
        return "does not say the review is still open"
    return ""
