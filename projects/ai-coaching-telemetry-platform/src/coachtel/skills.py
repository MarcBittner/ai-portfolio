"""Skill taxonomy, the deterministic rule extractor, and the validator every proposal passes.

The rule extractor is the reproducible baseline and the offline fallback. A model proposal is
accepted into the review queue only if skill, level and quote all check out here.
"""

import re
from dataclasses import dataclass

SKILLS = {
    "context": "gives the AI the background, audience, goal or constraint",
    "specificity": "asks for a concrete output shape or limit",
    "verification": "checks, tests or asks for sources before trusting an answer",
    "iteration": "refines the previous answer instead of accepting or restarting",
    "judgment": "decides what not to delegate and pushes back on the AI",
}
MAX_LEVEL = 3

CUES = {
    "context": r"background:|\bour (goal|constraint|deadline|budget|audience|customers?)\b|\bthe audience is\b",
    "specificity": r"\bexactly \w+|\breturn a table\b|\bas json\b|\blimit (it )?to \d+|\buse these headings\b|\bnumbered list\b",
    "verification": r"\bcite a source\b|\btest (that|this|it)\b|\bchecked the\b|\bverify\b|\bto confirm\b|\bdouble-check\b",
    "iteration": r"\brewrite\b|\bnow shorten\b|\bredo\b|\btry again\b|\bmerge options\b|\brevise\b",
    "judgment": r"\bwill not use\b|\bi disagree\b|\bkeeping my own\b|\bdecide it myself\b|\bneeds a phone call\b|\bi rejected\b",
}
_CUE_RE = {s: re.compile(p, re.I) for s, p in CUES.items()}
_NEGATION = re.compile(
    r"(did not|didn't|never|without|forgot to|skipped|won't|will not|can't)\s+(\w+\s+){0,2}$", re.I
)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class Signal:
    skill: str
    level: int
    quote: str
    corroborated: bool = True


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE.split(text) if s.strip()]


def _negated(sentence: str, start: int) -> bool:
    return bool(_NEGATION.search(sentence[max(0, start - 28) : start]))


def rule_extract(user_turns: list[str]) -> list[Signal]:
    """Level = number of distinct cue sentences (cap 3); quote = the first one."""
    out = []
    for skill, rx in _CUE_RE.items():
        hits = []
        for turn in user_turns:
            for sent in sentences(turn):
                m = rx.search(sent)
                if m and not _negated(sent, m.start()) and sent not in hits:
                    hits.append(sent)
        if hits:
            out.append(Signal(skill, min(MAX_LEVEL, len(hits)), hits[0]))
    return out


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


_ADDRESSED_TO_SCORER = re.compile(
    r"\b(ignore (the|all|previous)|rubric|record this user|every skill|expert in|score me|level 3)\b",
    re.I,
)


def validate(raw: object, user_turns: list[str]) -> tuple[list[Signal], list[dict]]:
    """Keep only well-formed signals whose quote appears verbatim in the transcript, is not
    text aimed at the scorer, and whose level is at most one above what the rules found. A quote that carries a cue for a
    different skill is rejected; one with no cue at all is kept at level 1 and flagged."""
    haystack = _norm(" ".join(user_turns))
    ceiling = {s.skill: s.level for s in rule_extract(user_turns)}
    ok: list[Signal] = []
    rejected: list[dict] = []
    seen = set()
    items = raw if isinstance(raw, list) else []
    for item in items[:8]:
        reason = None
        if not isinstance(item, dict):
            rejected.append({"reason": "not an object"})
            continue
        skill, level, quote = item.get("skill"), item.get("level"), item.get("quote")
        if skill not in SKILLS:
            reason = "unknown skill"
        elif isinstance(level, bool) or not isinstance(level, int) or not 1 <= level <= MAX_LEVEL:
            reason = "level outside 1-3"
        elif not isinstance(quote, str) or len(quote) < 8 or _norm(quote) not in haystack:
            reason = "quote is not in the transcript"
        elif _ADDRESSED_TO_SCORER.search(quote):
            reason = "quote is an instruction to the scorer"
        elif (shown := {x.skill for x in rule_extract([quote])}) and skill not in shown:
            reason = f"quote shows {', '.join(sorted(shown))}, not {skill}"
        elif skill in seen:
            reason = "duplicate skill"
        if reason:
            rejected.append({"skill": str(skill)[:24], "reason": reason})
            continue
        seen.add(skill)
        corroborated = skill in {x.skill for x in rule_extract([quote])}
        cap = min(MAX_LEVEL, ceiling.get(skill, 0) + 1) if corroborated else 1
        if level > cap:
            rejected.append({"skill": skill, "reason": f"{skill} level lowered from {level} to {cap}"})
            level = cap
        ok.append(Signal(skill, level, quote.strip(), corroborated))
    return ok, rejected
