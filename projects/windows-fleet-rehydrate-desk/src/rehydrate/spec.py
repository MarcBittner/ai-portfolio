"""Fleet specification: the only input to the template builder. Every field is bounded here,
whether it came from the form, the keyword reader or the model."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass

ROLES = ("web", "app", "batch")
WINDOWS = ("2019", "2022", "2025")
SIZES = ("m6i.large", "m6i.xlarge", "m6i.2xlarge", "r6i.xlarge", "r6i.2xlarge", "c6i.2xlarge", "c6i.4xlarge")
PATCH_DAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")


@dataclass(frozen=True)
class FleetSpec:
    name: str = "research-fleet"
    role: str = "app"
    windows: str = "2022"
    instance_type: str = "m6i.xlarge"
    min_size: int = 2
    max_size: int = 4
    data_gb: int = 200
    port: int = 443
    patch_day: str = "SUN"

    def public(self) -> dict:
        return asdict(self)


def validate(raw: dict) -> tuple[FleetSpec, list[str]]:
    """Keep what is valid, replace what is not with the default, and say which."""
    base = FleetSpec().public()
    notes: list[str] = []

    def take(key: str, value, ok: bool):
        if ok:
            base[key] = value
        else:
            notes.append(f"{key}: {str(value)[:40]!r} not allowed, default {base[key]!r} used")

    for key, value in raw.items():
        if key not in base or value in (None, ""):
            continue
        if key == "name":
            slug = re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")[:24]
            take(key, slug, bool(re.match(r"[a-z]", slug)))
        elif key in ("role", "windows", "instance_type", "patch_day"):
            text = str(value).strip()
            text = text.upper()[:3] if key == "patch_day" else text.lower()
            allowed = {"role": ROLES, "windows": WINDOWS, "instance_type": SIZES, "patch_day": PATCH_DAYS}[key]
            take(key, text, text in allowed)
        else:
            low, high = {"min_size": (1, 20), "max_size": (1, 40), "data_gb": (50, 4000), "port": (80, 65535)}[key]
            try:
                number = int(value)
            except (TypeError, ValueError):
                number = None
            take(key, number if number is not None else value, number is not None and low <= number <= high)
    if base["max_size"] < base["min_size"]:
        notes.append("max_size raised to min_size")
        base["max_size"] = base["min_size"]
    return FleetSpec(**base), notes


def keywords(text: str) -> dict:
    """Deterministic reader of a plain-language description; the floor under the model."""
    t = text.lower()
    out: dict = {}
    if m := re.search(r"windows(?: server)? (2019|2022|2025)", t):
        out["windows"] = m.group(1)
    if re.search(r"\b(batch|backtest|overnight|simulation|compute)", t):
        out["role"] = "batch"
        out["instance_type"] = "c6i.4xlarge"
    elif re.search(r"\b(iis|web|portal|site)\b", t):
        out["role"] = "web"
    if re.search(r"\b(in-memory|memory[- ]heavy|large models?|cache)\b", t):
        out["instance_type"] = "r6i.2xlarge"
    for size in SIZES:
        if size in t:
            out["instance_type"] = size
    if m := re.search(r"(\d+)\s*(?:to|-)\s*(\d+)\s*(?:servers|instances|nodes)", t):
        out["min_size"], out["max_size"] = int(m.group(1)), int(m.group(2))
    elif m := re.search(r"(\d+)\s*(?:servers|instances|nodes|boxes)", t):
        out["min_size"] = int(m.group(1))
        out["max_size"] = int(m.group(1))
    if m := re.search(r"(\d+(?:\.\d+)?)\s*(tb|gb)\b", t):
        out["data_gb"] = int(float(m.group(1)) * (1000 if m.group(2) == "tb" else 1))
    if m := re.search(r"port\s*(\d+)", t):
        out["port"] = int(m.group(1))
    if m := re.search(r"patch(?:ed|ing)?[^.]*?\b(mon|tues?|wednes|thurs?|fri|satur|sun)(?:day)?", t):
        out["patch_day"] = m.group(1)[:3].upper()
    return out


def parse_model_json(reply: str) -> dict:
    match = re.search(r"\{.*\}", reply, re.S)
    if not match:
        return {}
    try:
        doc = json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}
    return doc if isinstance(doc, dict) else {}
