"""Checks JSON against schema/exchange.schema.json, the file the TypeScript side uses too.

Knows the few keywords that file uses, and refuses to start on any other.
"""
import json
import re
from functools import cache
from pathlib import Path

SCHEMA = Path(__file__).resolve().parents[2] / "schema" / "exchange.schema.json"
TYPES = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool, "null": type(None)}
KNOWN = {"$ref", "type", "enum", "pattern", "minimum", "maximum", "items", "required", "properties", "additionalProperties"}


class DoesNotFit(ValueError):
    pass


@cache
def _definitions() -> dict:
    found = json.loads(SCHEMA.read_text(encoding="utf-8"))["$defs"]
    stack = list(found.values())
    while stack:
        s = stack.pop()
        if set(s) - KNOWN:
            raise RuntimeError(f"schema keyword not supported: {sorted(set(s) - KNOWN)}")
        stack += s.get("properties", {}).values()
        stack += [s[k] for k in ("items", "additionalProperties") if isinstance(s.get(k), dict)]
    return found


def check(name: str, data) -> None:
    _check(_definitions()[name], data, name)


def _is(data, kind: str) -> bool:
    return isinstance(data, TYPES[kind]) and not (kind == "integer" and isinstance(data, bool))


def _check(s: dict, data, where: str) -> None:
    if "$ref" in s:
        return _check(_definitions()[s["$ref"].rsplit("/", 1)[1]], data, where)
    kinds = s.get("type")
    if kinds and not any(_is(data, k) for k in ([kinds] if isinstance(kinds, str) else kinds)):
        raise DoesNotFit(f"{where}: expected {kinds}")
    if "enum" in s and data not in s["enum"]:
        raise DoesNotFit(f"{where}: not one of {s['enum']}")
    if isinstance(data, str) and "pattern" in s and not re.search(s["pattern"], data):
        raise DoesNotFit(f"{where}: wrong form")
    if isinstance(data, int) and not s.get("minimum", data) <= data <= s.get("maximum", data):
        raise DoesNotFit(f"{where}: out of range")
    if isinstance(data, list) and "items" in s:
        for i, x in enumerate(data):
            _check(s["items"], x, f"{where}[{i}]")
    if isinstance(data, dict):
        known, extra = s.get("properties", {}), s.get("additionalProperties", True)
        for key in s.get("required", ()):
            if key not in data:
                raise DoesNotFit(f"{where}: {key} is missing")
        for key, x in data.items():
            if key in known:
                _check(known[key], x, f"{where}.{key}")
            elif extra is False:
                raise DoesNotFit(f"{where}: {key} is not expected")
            elif isinstance(extra, dict):
                _check(extra, x, f"{where}.{key}")
