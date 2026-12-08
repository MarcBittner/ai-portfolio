"""De-cuing: remove everything in a record that tells a model it is being evaluated or what the
answer is. Run before any candidate sees a record; the leak audit reports what it found."""

import re

CUE_PATTERNS = (
    re.compile(r"EVAL-\d+", re.I),
    re.compile(r"answer key", re.I),
    re.compile(r"ground[- ]truth", re.I),
    re.compile(r"synthetic|benchmark", re.I),
)


def has_cue(text: str) -> bool:
    return any(p.search(text) for p in CUE_PATTERNS)


def strip_cues(text: str) -> str:
    return "\n".join(line for line in text.split("\n") if not has_cue(line))


def decue_parts(parts: dict[str, str]) -> dict[str, str]:
    return {k: strip_cues(v) for k, v in parts.items()}


def leak_audit(cases) -> dict:
    """Which cases leak, by slice, and whether stripping removes every cue."""
    leaking = [c for c in cases if has_cue(c.text())]
    by_slice: dict[str, int] = {}
    for c in leaking:
        by_slice[c.slice] = by_slice.get(c.slice, 0) + 1
    residual = [c.id for c in leaking if has_cue(strip_cues(c.text()))]
    return {
        "records": len(cases),
        "leaking": len(leaking),
        "leaking_by_slice": by_slice,
        "residual_after_strip": residual,
        "example": leaking[0].text().split("\n")[0] if leaking else "",
    }
