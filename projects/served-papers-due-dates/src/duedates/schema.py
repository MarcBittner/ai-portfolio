"""Check a reading against data/schema.json. Anything extra, missing or of the wrong kind rejects the answer."""

import json
from datetime import date

from .readings import SCHEMA

KINDS = {"object": dict, "array": list, "string": str, "boolean": bool, "integer": int, "null": type(None)}


def _ok(value, rule) -> bool:
    kinds = rule["type"] if isinstance(rule["type"], list) else [rule["type"]]
    if not any(type(value) is KINDS[k] for k in kinds):
        return False
    if "enum" in rule and value not in rule["enum"]:
        return False
    if value is None:
        return True
    if rule.get("format") == "date":
        try:
            return date.fromisoformat(value).isoformat() == value
        except ValueError:
            return False
    if isinstance(value, str):
        return len(value.strip()) >= rule.get("minLength", 0)
    if type(value) is int:
        return value >= rule.get("minimum", value)
    if isinstance(value, list):
        return all(_ok(item, rule["items"]) for item in value)
    if isinstance(value, dict):
        return set(value) == set(rule["required"]) and all(_ok(value[k], rule["properties"][k]) for k in value)
    return True


def parse(text: str) -> dict | None:
    body = text.strip()
    if body.startswith("```"):
        body = body.split("\n", 1)[-1].rsplit("```", 1)[0]
    try:
        value = json.loads(body)
    except (ValueError, RecursionError):
        return None
    return value if _ok(value, SCHEMA) else None
