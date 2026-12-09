"""Clinical boundary: sentences with clinical content stay out of the model prompt and out of the operations ticket."""
from __future__ import annotations

import re

CLINICAL = re.compile(
    r"\b(depress\w*|anxi\w*|panic|ptsd|trauma\w*|bipolar|adhd|ocd|schizo\w*|psychos\w*|insomnia|sleep\w*|grief|grieving|suicid\w*|self[- ]harm\w*|cutting|overdos\w*|"
    r"diagnos\w*|symptom\w*|medication\w*|sertraline|fluoxetine|lexapro|escitalopram|bupropion|lithium|adderall|xanax|\d+ ?mg|prescri\w*|relapse\w*|drinking|alcohol\w*|substance|"
    r"sobriety|eating disorder|anorexi\w*|bulimi\w*|hopeless\w*|crying|mood|intrusive|flashback\w*|hospitaliz\w*|abuse\w*|divorce|panic attacks?|hurt(?:ing)? (?:myself|herself|himself|themselves)|"
    r"not (?:want|wanting) to (?:be here|live|wake up)|end (?:it all|my life)|better off without)\b",
    re.I,
)
CRISIS = re.compile(
    r"\b(suicid\w*|self[- ]harm\w*|overdos\w*|hurt(?:ing)? (?:myself|herself|himself|themselves)|not (?:want|wanting) to (?:be here|live|wake up)|end (?:it all|my life)"
    r"|better off without|kill (?:myself|herself|himself))\b",
    re.I,
)


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<!\bDr\.)(?<!\bMr\.)(?<!\bMs\.)(?<!\bMrs\.)(?<!\bMx\.)(?<=[.!?])\s+|\n+", text) if s.strip()]


def split(text: str) -> tuple[str, list[str]]:
    kept, withheld = [], []
    for s in sentences(text):
        (withheld if CLINICAL.search(s) else kept).append(s)
    return "\n".join(kept), withheld


def is_crisis(text: str) -> bool:
    return bool(CRISIS.search(text))
