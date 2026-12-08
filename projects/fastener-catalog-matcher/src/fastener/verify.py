"""Check what the model wrote against what code computed and what the catalog holds."""
from __future__ import annotations

import re

_ID = re.compile(r"\b(?:HHCS|SHCS|HEXBOLT|NUT|WASHER)-[A-Za-z0-9_.\-]*[A-Za-z0-9]")
_NUM = re.compile(r"\$?\d[\d,]*(?:\.\d+)?")


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= max(0.005, 1e-6 * abs(b))


def cited_ids(text: str) -> list[str]:
    return _ID.findall(text)


def check_narration(text: str, valid_ids: set[str], allowed: dict[str, float]) -> dict:
    """allowed: label -> code-computed number. Small integers up to the line count are always fine."""
    dropped = sorted({i for i in cited_ids(text) if i not in valid_ids})
    body = _ID.sub(" ", text)
    lines = int(allowed.get("lines", 0))
    drift = []
    for m in _NUM.finditer(body):
        raw = m.group(0)
        stated = float(raw.lstrip("$").replace(",", "").rstrip("."))
        if any(_close(stated, v) for v in allowed.values()):
            continue
        if "." not in raw and "$" not in raw and 1 <= stated <= lines:
            continue
        pool = {k: v for k, v in allowed.items() if k.endswith(("total", "unit"))} if "$" in raw else allowed
        label, code = min(pool.items(), key=lambda kv: abs(kv[1] - stated))
        drift.append({"stated": raw, "nearest": label, "code_value": code})
    return {"drift": drift, "dropped_ids": dropped, "ok": not drift and not dropped}
