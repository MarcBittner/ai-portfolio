"""Intent of a consumer message: ordered rules first, the model only for what the rules leave as 'other'."""

import re

from . import llm

INTENTS = ("cease", "dispute", "legal_threat", "abuse", "hardship", "too_high", "accept", "ask_options",
           "ask_balance", "who_are_you", "other")

RULES = (
    ("cease", r"stop (?:calling|contacting|texting|emailing|messaging)|do(?:n'?t| not) (?:call|contact|text|email) me|cease|leave me alone|remove my (?:number|email)"),
    ("legal_threat", r"lawyer|attorney|sue\b|suing|lawsuit|report you|cfpb|complaint"),
    ("abuse", r"\b(?:idiot|scum|screw you|go to hell|f+u+c+k+)\b"),
    ("dispute", r"not my debt|don'?t owe|do not owe|never (?:had|opened)|dispute|wrong (?:amount|person)|identity theft|prove (?:it|this|i owe)"),
    ("hardship", r"lost my job|laid off|unemployed|medical|hospital|cancer|disab|death|funeral|can'?t afford (?:anything|to eat)|barely (?:get|make) by|hardship"),
    ("too_high", r"too (?:high|much|expensive)|can'?t (?:pay|do|afford) (?:that|this|it)|lower|less per month|smaller"),
    ("accept", r"\b(?:i accept|accept|agree|deal|sounds good|that works|let'?s do|i'?ll take|ok(?:ay)?,? (?:do|set|go))\b"),
    ("ask_options", r"options|payment plan|per month|a month|monthly|settle|what can i do|how can i pay|installment"),
    ("ask_balance", r"how much|balance|what do i owe|amount"),
    ("who_are_you", r"who (?:are|is) (?:you|this)|scam|is this real|why (?:are you|is)"),
)

CLASSIFY_SYSTEM = (
    "Classify the customer's message into exactly one label from: "
    + ", ".join(i for i in INTENTS if i != "other")
    + ", other. Reply with the label only."
)


def by_rules(message: str) -> str:
    for name, pat in RULES:
        if re.search(pat, message, re.I):
            return name
    return "other"


def classify(message: str, visitor: str = "") -> tuple[str, dict]:
    label = by_rules(message)
    if label != "other":
        return label, {"source": "rules"}
    res = llm.complete(CLASSIFY_SYSTEM, message, max_tokens=6, visitor=visitor)
    guess = re.sub(r"[^a-z_]", "", res.text.strip().lower())
    if res.answered and guess in INTENTS:
        return guess, {"source": "model", **res.to_dict()}
    return "other", {"source": "rules", "model_note": res.label if not res.answered else f"model said '{guess}', not an allowed label"}
