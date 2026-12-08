"""Logline -> shot list. The model may describe shots; code owns count, durations and the needs vocabulary."""

import re

from render_planner.catalog import NEEDS

MIN_SHOTS, MAX_SHOTS, MAX_DESC = 4, 8, 120
PADS = [
    "Establishing wide shot of the setting",
    "Closing shot that holds on the final image",
    "Cutaway detail shot",
    "Reaction shot",
    "Transition shot",
]
DETECT_ORDER = ["text", "stylized", "motion", "faces", "landscape"]
KEYWORDS = {
    "faces": r"\b(she|he|they|face|says|speaks|talks|portrait|smiles|cries|interview|actor)\b",
    "motion": r"\b(chase|run|runs|fly|flies|drive|race|fight|jump|crash|storm|dance|gallop)\w*",
    "landscape": r"\b(city|mountain|desert|ocean|sea|sky|forest|valley|skyline|coast|field|river)s?\b",
    "text": r"\b(title|sign|poster|logo|caption|text|headline|credits)\b",
    "stylized": r"\b(painting|anime|cartoon|watercolor|sketch|comic|claymation|noir)\b",
}


def split_durations(total: int, n: int) -> list[int]:
    base, extra = divmod(total, n)
    return [base + (1 if i < extra else 0) for i in range(n)]


def rules_shots(logline: str, total_secs: int) -> list[dict]:
    beats = [b.strip() for b in re.split(r"[.;!?]|, then | then | and then ", logline) if len(b.strip()) > 3]
    beats = beats[:MAX_SHOTS]
    target = min(MAX_SHOTS, max(MIN_SHOTS, -(-total_secs // 6)))
    k = 0
    while len(beats) < target:
        pad = PADS[k] if k < len(PADS) else f"Additional cutaway {k}"
        k += 1
        if pad.startswith("Establishing"):
            beats.insert(0, pad)
        elif pad.startswith("Closing"):
            beats.append(pad)
        else:
            beats.insert(len(beats) // 2, pad)
    out = []
    for b, secs in zip(beats, split_durations(total_secs, len(beats)), strict=True):
        need = next((n for n in DETECT_ORDER if re.search(KEYWORDS[n], b, re.I)), "landscape")
        out.append({"desc": b[:MAX_DESC], "need": need, "secs": secs})
    return out


def validate(parsed: object, total_secs: int) -> tuple[list[dict] | None, list[str]]:
    """Accept a model reply only if it has the exact shape asked for; durations come from code."""
    problems = []
    if not isinstance(parsed, dict) or set(parsed) != {"shots"} or not isinstance(parsed["shots"], list):
        return None, ['reply must be exactly {"shots": [...]}']
    items = parsed["shots"]
    if not MIN_SHOTS <= len(items) <= MAX_SHOTS:
        problems.append(f"{len(items)} shots, expected {MIN_SHOTS} to {MAX_SHOTS}")
    for i, it in enumerate(items, 1):
        if not isinstance(it, dict) or set(it) != {"desc", "need"}:
            problems.append(f"shot {i}: fields must be exactly desc and need")
            continue
        if it["need"] not in NEEDS:
            problems.append(f"shot {i}: unknown need {it['need']!r}")
        if not isinstance(it["desc"], str) or not 3 <= len(it["desc"]) <= MAX_DESC:
            problems.append(f"shot {i}: description missing or over {MAX_DESC} characters")
        elif re.search(r"https?://|ignore|instruction|budget|credit", it["desc"], re.I):
            problems.append(f"shot {i}: description contains a link or instruction-like text")
    if problems:
        return None, problems
    secs = split_durations(total_secs, len(items))
    return [{"desc": it["desc"], "need": it["need"], "secs": s} for it, s in zip(items, secs, strict=True)], []
