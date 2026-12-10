"""Threat review: a gap is a trigger sentence in the text with no matching control sentence."""
import json
import re
from pathlib import Path

DATA = Path(__file__).parent / "data"
THREATS: list[dict] = json.loads((DATA / "threats.json").read_text())
BY_ID = {t["id"]: t for t in THREATS}


def sentences(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if p.strip()]


def _first(patterns: list[str], sents: list[str]) -> str:
    return next((s for s in sents if any(re.search(p, s.lower()) for p in patterns)), "")


def review(text: str) -> list[dict]:
    sents = sentences(text)
    out = []
    for t in THREATS:
        trigger = _first(t["triggers"], sents)
        if not trigger:
            continue
        control = _first(t["controls"], sents)
        out.append({k: t[k] for k in ("id", "title", "stride", "severity", "owner", "fix", "impact")}
                   | {"state": "addressed" if control else "gap", "trigger": trigger, "control": control})
    return sorted(out, key=lambda f: (f["state"] != "gap", f["severity"] != "high", f["id"]))
