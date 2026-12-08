"""Dependency patch status: installed versions against a minimum-safe list.

The advisory list is synthetic sample data, shipped as a file so the check is reproducible.
"""

from __future__ import annotations

import json
from importlib import metadata
from pathlib import Path

ADVISORIES = Path(__file__).with_name("advisories.json")


def _key(v: str) -> tuple[int, ...]:
    parts = []
    for p in v.split("."):
        digits = "".join(ch for ch in p if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def status(installed: dict[str, str] | None = None) -> list[dict]:
    rules = json.loads(ADVISORIES.read_text())
    out = []
    for r in rules:
        if installed is not None:
            ver = installed.get(r["package"])
        else:
            try:
                ver = metadata.version(r["package"])
            except metadata.PackageNotFoundError:
                ver = None
        if ver is None:
            state = "not installed"
        elif _key(ver) < _key(r["fixed_in"]):
            state = "needs patch"
        else:
            state = "patched"
        out.append({**r, "installed": ver, "state": state})
    return out
