"""Check what a model said against what code computed."""
from __future__ import annotations

import re

_NUM = re.compile(r"(\d[\d,]*\.?\d*)\s*kg", re.IGNORECASE)
_ID = re.compile(r"\bL\d{2,3}\b")
TOL = 0.005


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= max(TOL * abs(b), 0.0005)


def check_narration(text: str, line_ids: set[str], allowed: dict[str, float], total: float) -> dict:
    """allowed: label -> code value in kg. Returns drift, dropped ids and a corrected text."""
    drift = []
    corrected = text
    for m in _NUM.finditer(text):
        stated = float(m.group(1).replace(",", ""))
        if any(_close(stated, v) for v in allowed.values()):
            continue
        ctx = text[max(0, m.start() - 40):m.start()].lower()
        label, expected = ("total", total) if "total" in ctx else min(
            allowed.items(), key=lambda kv: abs(kv[1] - stated))
        drift.append({"stated_kg": stated, "code_kg": expected, "against": label})
        corrected = corrected.replace(m.group(0), f"{expected:g} kg", 1)
    cited = _ID.findall(text)
    dropped = sorted({c for c in cited if c not in line_ids})
    for d in dropped:
        corrected = re.sub(rf"\s*\(?\b{d}\b\)?", "", corrected)
    return {"drift": drift, "dropped_ids": dropped, "corrected": corrected,
            "ok": not drift and not dropped}
