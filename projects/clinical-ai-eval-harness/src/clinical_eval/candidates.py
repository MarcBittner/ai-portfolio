"""Candidate systems under evaluation. Rule-based on purpose: they are deterministic, free and
differ in exactly the ways the harness has to detect (negation, a dropped modality, an answer-key
shortcut)."""

import re
from dataclasses import dataclass

from clinical_eval.lexicon import ROUTINE, URGENT, find_phrases

KEY_RE = re.compile(r"answer key:\s*(urgent|routine|no_action)", re.I)


@dataclass
class Candidate:
    name: str
    description: str
    negation_aware: bool
    ignores: tuple[str, ...] = ()
    reads_key: bool = False


CANDIDATES = {
    "v1-keyword": Candidate("v1-keyword", "Keyword match over every modality; ignores negation.", False),
    "v2-negation-aware": Candidate(
        "v2-negation-aware", "Keyword match over every modality with negation handling. The baseline.", True
    ),
    "v3-audio-light": Candidate(
        "v3-audio-light", "v2 with the audio transcript dropped to cut latency. A change that regresses.",
        True, ignores=("audio",),
    ),
    "v4-key-reader": Candidate(
        "v4-key-reader", "Uses a leaked answer key when the record has one, else v1 behaviour.", False,
        reads_key=True,
    ),
}
BASELINE = "v2-negation-aware"


def predict(name: str, parts: dict[str, str]) -> tuple[str, list[str]]:
    """Label and the evidence phrases it cites. ``parts`` holds note/scan/audio text."""
    cand = CANDIDATES[name]
    if cand.reads_key:
        m = KEY_RE.search(parts.get("note", ""))
        if m:
            return m.group(1).lower(), []
    text = "\n".join(v for k, v in parts.items() if k not in cand.ignores and v)
    skip = cand.negation_aware
    urgent = find_phrases(text, URGENT, skip_negated=skip)
    if urgent:
        return "urgent", urgent
    routine = find_phrases(text, ROUTINE, skip_negated=skip)
    if routine:
        return "routine", routine
    return "no_action", []
