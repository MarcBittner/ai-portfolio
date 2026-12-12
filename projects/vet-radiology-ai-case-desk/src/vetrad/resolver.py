"""Turns one AI read into one proposed way to present it. Plain code: no model decides who is paged or what is shown."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

VALIDATED_SPECIES = ("dog", "cat")
MIN_QUALITY = 60
SHOW_CONFIDENCE = 70
STRONG_CONFIDENCE = 85
NORMAL_CONFIDENCE = 90
CRITICAL = {"PTX", "FB"}

FLAGS = {
    "PTX": "Suspected pneumothorax",
    "FB": "Suspected foreign body",
    "FX": "Suspected fracture",
    "CARD": "Suspected cardiomegaly",
    "NRM": "No abnormality found",
}

NOTE_FLAGS = {
    "severe_signs": r"\b(collaps\w*|labou?red breathing|difficulty breathing|cyanos\w*|pale gums|unresponsive|seizur\w*)\b",
    "ingestion": r"\b(ate|eaten|swallow\w*|ingest\w*|chew\w*)\b",
    "recheck": r"\b(recheck|follow-?up|previous study|last month)\b",
}


@dataclass
class Fix:
    action: str
    title: str
    audience: str  # radiologist | vet | tech
    evidence: list[str] = field(default_factory=list)
    needs_reason: bool = False
    allowed: bool = True

    def to_dict(self) -> dict:
        return asdict(self)


def note_flags(note: str) -> list[str]:
    return [name for name, pattern in NOTE_FLAGS.items() if re.search(pattern, note, re.I)]


def resolve(flag: str, facts: dict) -> Fix:
    if flag not in FLAGS:
        return Fix("manual_review", "No rule for this AI flag: a radiologist reads it unaided", "radiologist",
                   [f"AI flag {flag}"], allowed=False)
    note = facts.get("note", "")
    flags = set(note_flags(note))
    noted = [f'Clinic note: "{note}"'] if note else []
    species, quality, conf = facts["species"], facts["quality"], facts["confidence"]
    ev = [f"AI read: {facts['finding']}", f"AI confidence {conf}%"]

    if species not in VALIDATED_SPECIES:
        return Fix("withhold_ai", "Hide the AI read: this species is outside what the model was checked on",
                   "radiologist", [f"Patient species: {species}", f"The model was validated for {', '.join(VALIDATED_SPECIES)}"]
                   + noted)

    if quality < MIN_QUALITY:
        return Fix("request_repeat_views", "Ask the technician to repeat the views", "tech",
                   [f"Image quality score {quality} of 100; the AI read needs {MIN_QUALITY}"] + noted)

    severe = "severe_signs" in flags
    if flag == "NRM":
        if severe:
            return Fix("radiologist_first", "Do not publish as normal: the note describes severe signs", "radiologist",
                       ev + noted + ["A normal AI read is not shown to the vet until a radiologist has signed."])
        if conf < NORMAL_CONFIDENCE:
            return Fix("radiologist_first", "Radiologist reads first: the AI is not sure enough to call it normal",
                       "radiologist", ev + noted)
        return Fix("publish_normal", "Publish the preliminary normal read to the vet", "vet",
                   ev + ["Labelled preliminary; the radiologist's report still follows."])

    if conf < SHOW_CONFIDENCE:
        return Fix("radiologist_first", "Radiologist reads first: the AI read stays hidden", "radiologist",
                   ev + [f"Below {SHOW_CONFIDENCE}% the AI read is not shown to the vet."] + noted)

    if flag in CRITICAL or severe:
        if conf >= STRONG_CONFIDENCE:
            return Fix("page_stat", "Page the on-call radiologist now", "radiologist",
                       ev + noted + ["Time-sensitive finding: the AI read is attached to the page."])
        return Fix("page_with_caveat", "Page the on-call radiologist: the AI is unsure", "radiologist",
                   ev + noted + [f"Confidence is under {STRONG_CONFIDENCE}%, so the page says so."])

    if conf >= STRONG_CONFIDENCE:
        return Fix("publish_overlay", "Publish the preliminary AI read to the vet", "vet",
                   ev + noted + ["Labelled preliminary; queued for the next radiologist review."])
    return Fix("publish_with_caveat", "Publish early to the vet with the uncertainty shown", "vet",
               ev + noted + [f"Confidence is under {STRONG_CONFIDENCE}%."], needs_reason=True)
