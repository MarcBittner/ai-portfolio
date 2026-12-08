"""Minimal JSON-Schema subset validator: type, required, enum, pattern, maxLength, no extra keys."""
from __future__ import annotations

import re


def validate(args: object, schema: dict) -> list[str]:
    if not isinstance(args, dict):
        return ["arguments must be an object"]
    props = schema.get("properties", {})
    errs = [f"missing required '{k}'" for k in schema.get("required", []) if k not in args]
    for k, v in args.items():
        spec = props.get(k)
        if spec is None:
            errs.append(f"unexpected argument '{k}'")
            continue
        if spec.get("type") == "string" and not isinstance(v, str):
            errs.append(f"'{k}' must be a string")
            continue
        if "enum" in spec and v not in spec["enum"]:
            errs.append(f"'{k}' must be one of {spec['enum']}")
        if "pattern" in spec and not re.fullmatch(spec["pattern"], v):
            errs.append(f"'{k}' does not match {spec['pattern']}")
        if "maxLength" in spec and len(v) > spec["maxLength"]:
            errs.append(f"'{k}' longer than {spec['maxLength']}")
    return errs
