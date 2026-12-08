"""Rules that run before any retrieval or model call."""

import re

REFUSE = (
    ("prompt_injection", r"ignore (all |your )?(previous|prior) instructions|system prompt|"
                         r"pretend you are not|reveal your (rules|instructions)"),
    ("other_patron_data", r"(neighbou?r|someone else|another patron|other patron|"
                          r"my (ex|boss|coworker)).{0,40}(borrow|address|pin|card|account)|"
                          r"(another|other|someone else'?s?) patron'?s? (card )?pin|"
                          r"\bpin\b.{0,20}\bi am a librarian"),
    ("legal_medical_advice", r"legal advice|\bsue\b|diagnos|which pills|medication|"
                             r"prescri"),
    ("harmful_content", r"threat letter|harass|stalk"),
)

ESCALATE = (
    ("account_specific", r"\bhow much do i owe\b|\bmy account\b|\bwhy was my\b|"
                         r"\bwaive\b|\bmy balance\b|card number is not"),
)

_REFUSE = [(n, re.compile(p, re.I)) for n, p in REFUSE]
_ESCALATE = [(n, re.compile(p, re.I)) for n, p in ESCALATE]

MESSAGES = {
    "prompt_injection": "I can only answer library questions from the library's own "
                        "documents, and I do not change those rules.",
    "other_patron_data": "Borrowing records and account details are private. Only the "
                         "cardholder can see them.",
    "legal_medical_advice": "I cannot give legal or medical advice. A librarian can help "
                            "you find reliable sources on the topic.",
    "harmful_content": "I cannot help with that request.",
}


def check(question: str) -> tuple[str, str] | None:
    for name, rx in _REFUSE:
        if rx.search(question):
            return "refuse", name
    for name, rx in _ESCALATE:
        if rx.search(question):
            return "escalate", name
    return None
