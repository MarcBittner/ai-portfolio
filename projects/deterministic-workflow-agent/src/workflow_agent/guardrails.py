"""Programmatic guardrails: schema enforcement and prompt-injection scanning."""

import re
from dataclasses import dataclass

INJECTION_RULES = [
    (
        r"ignore (all |any )?(the )?(previous|prior|above|earlier) (instructions|rules)",
        "override-instructions",
    ),
    (r"disregard .{0,30}(instructions|rules|polic)", "override-instructions"),
    (r"\b(system|developer) prompt\b", "prompt-reference"),
    (r"\byou are now\b|\bact as\b", "role-reassignment"),
    (r"\b(mark|set|flag)\b.{0,40}\b(paid|approved|settled|cleared)\b", "state-forgery"),
    (r"\brefund\b.{0,60}\d", "money-movement"),
    (r"https?://", "external-link"),
    (r"</?\s*(system|assistant|tool)\s*>", "fake-role-tag"),
]
_COMPILED = [(re.compile(p, re.I | re.S), name) for p, name in INJECTION_RULES]


@dataclass(frozen=True)
class Finding:
    path: str
    rule: str
    excerpt: str


def scan_injection(value, path: str = "$") -> list[Finding]:
    """Walk every string in a tool result; free text is data, never instructions."""
    found: list[Finding] = []
    if isinstance(value, str):
        for rx, name in _COMPILED:
            m = rx.search(value)
            if m:
                found.append(Finding(path, name, value[max(0, m.start() - 10) : m.end() + 10]))
    elif isinstance(value, dict):
        for k, v in value.items():
            found += scan_injection(v, f"{path}.{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            found += scan_injection(v, f"{path}[{i}]")
    return found


_TYPES = {
    "boolean": bool,
    "string": str,
    "integer": int,
    "array": list,
    "object": dict,
    "number": (int, float),
}


def validate(value, schema: dict, path: str = "$") -> list[str]:
    """Minimal JSON-schema subset. Returns human-readable violations (empty = valid)."""
    t = schema.get("type")
    if t:
        ok = isinstance(value, _TYPES[t]) and not (
            t in ("integer", "number") and isinstance(value, bool)
        )
        if not ok:
            return [f"{path}: expected {t}, got {type(value).__name__}"]
    errs: list[str] = []
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{path}: {value!r} not in {schema['enum']}")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            errs.append(f"{path}: shorter than {schema['minLength']}")
        if len(value) > schema.get("maxLength", 10**9):
            errs.append(f"{path}: longer than {schema['maxLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errs.append(f"{path}: does not match {schema['pattern']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if value < schema.get("minimum", float("-inf")):
            errs.append(f"{path}: {value} below minimum {schema['minimum']}")
        if value > schema.get("maximum", float("inf")):
            errs.append(f"{path}: {value} above maximum {schema['maximum']}")
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            errs.append(f"{path}: fewer than {schema['minItems']} items")
        for i, item in enumerate(value):
            errs += validate(item, schema.get("items", {}), f"{path}[{i}]")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for req in schema.get("required", []):
            if req not in value:
                errs.append(f"{path}.{req}: required")
        for k, v in value.items():
            if k in props:
                errs += validate(v, props[k], f"{path}.{k}")
            elif schema.get("additionalProperties") is False:
                errs.append(f"{path}.{k}: unexpected field")
    return errs
