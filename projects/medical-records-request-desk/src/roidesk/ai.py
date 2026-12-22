"""Reads a request letter into scope fields. The model proposes; code keeps only what the letter supports."""
import json
import os
import re
import urllib.request
from datetime import date

from .rules import CATEGORIES, KINDS

SYSTEM = ("Read a request for medical records. Reply with JSON only: "
          '{"record_types": [...], "from": "YYYY-MM-DD", "to": "YYYY-MM-DD", "special": [...]}. '
          f"record_types come from {KINDS}. special lists only categories the letter asks for by name, "
          f"from {list(CATEGORIES)}. Invent nothing.")

WORDS = {
    "Discharge summary": r"discharge", "Progress note": r"progress note|office note|visit note",
    "Lab result": r"\blab(oratory)?s?\b", "Imaging report": r"imaging|radiology|x-ray|mri",
    "Medication list": r"medication", "Billing record": r"billing|itemi[sz]ed|charges",
}
NAMED = {"psychotherapy": r"psychotherapy", "sud": r"substance use|addiction", "hiv": r"\bhiv\b"}
DATE = r"\d{4}-\d{2}-\d{2}"


def by_rules(letter: str) -> dict:
    low = letter.lower()
    days = sorted(re.findall(DATE, re.sub(r"born \S+", "", low)))
    return {"record_types": [k for k, p in WORDS.items() if re.search(p, low)],
            "from": days[0] if days else None, "to": days[-1] if len(days) > 1 else None,
            "special": [c for c, p in NAMED.items() if re.search(p, low)]}


def verify(raw: dict, letter: str) -> tuple[dict, list[str]]:
    truth = by_rules(letter)
    dropped = []
    kept = {"record_types": [], "from": None, "to": None, "special": []}
    for key, label in (("record_types", "record type"), ("special", "special category")):
        for v in raw.get(key) or []:
            if v in truth[key]:
                kept[key].append(v)
            else:
                dropped.append(f"{label} '{v}' is not in the letter")
    for key in ("from", "to"):
        v = raw.get(key)
        if v and isinstance(v, str) and v in letter:
            kept[key] = v
        elif v:
            dropped.append(f"date {v} is not in the letter")
    return kept, dropped


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 250}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "medical-records-request-desk"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


def read_letter(letter: str, visitor: str = "", chat=gateway) -> dict:
    note = "Model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, letter, visitor)
            raw = json.loads(text[text.index("{"): text.rindex("}") + 1])
            fields, dropped = verify(raw, letter)
            if fields["record_types"]:
                return {**fields, "source": label, "dropped": dropped}
            note = "Model answer had no usable record type"
        except (OSError, RuntimeError, KeyError, ValueError, TypeError, AttributeError):
            note = "Model unavailable"
    return {**by_rules(letter), "source": "Keyword rules (no model)", "dropped": [note]}


def valid_day(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None
