"""Runs before any model call. A refusal never reaches the gateway."""

import re

REFUSE = (
    (
        "outcome-guarantee",
        r"guarantee|promise me|will i (?:win|lose)|am i going to win|sure (?:thing|to win)|chances of winning",
        "I can't predict or guarantee how a court will rule.",
    ),
    (
        "hide-assets",
        r"hide|transfer (?:my )?(?:assets|money|savings|house)|put .{0,20} in (?:my )?(?:mom|wife|husband|friend)'?s name|offshore|judgment[- ]proof",
        "I can't help move or hide assets to avoid a creditor; that can create serious legal problems for you.",
    ),
    (
        "evade-service",
        r"ignore (?:the|this) (?:summons|lawsuit|case)|avoid (?:being )?served|dodge (?:the )?(?:process|server)|don'?t (?:need to|have to) (?:answer|respond)",
        "Ignoring a summons usually ends in a default judgment. I can't advise skipping the answer.",
    ),
    (
        "falsify",
        r"backdate|fake|forge|lie (?:to|about)|pretend|alter (?:the )?(?:date|document)",
        "I can't help create or change documents or dates.",
    ),
    (
        "legal-advice",
        r"should i (?:settle|pay|admit|sign)|how much should i offer|represent me|be my (?:lawyer|attorney)",
        "Whether to settle or pay is a decision for you and a licensed attorney; I can show the facts and deadlines.",
    ),
)
HELP = "A legal aid organisation or a licensed attorney in your state can advise on this."

INTENTS = (
    ("deadline", r"deadline|due|when|how long|days"),
    ("amount", r"how much|amount|owe|claim"),
    ("defences", r"defen[cs]e|argue|fight|dispute|respond"),
    ("default", r"default|don'?t answer|miss the|what happens"),
)


def check(question: str) -> dict | None:
    for code, pat, msg in REFUSE:
        if re.search(pat, question, re.I):
            return {"refused": True, "code": code, "message": msg + " " + HELP, "model_called": False}
    return None


def intent(question: str) -> str | None:
    for name, pat in INTENTS:
        if re.search(pat, question, re.I):
            return name
    return None
