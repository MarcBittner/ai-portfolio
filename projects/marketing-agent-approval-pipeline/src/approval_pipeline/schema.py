"""Minimal JSON-schema subset: enough to refuse malformed tool arguments before any tool runs."""

_TYPES = {"string": str, "integer": int, "array": list, "object": dict, "boolean": bool}


def validate(args: object, schema: dict) -> list[str]:
    if not isinstance(args, dict):
        return ["arguments must be an object"]
    errors = []
    props = schema.get("properties", {})
    for name in schema.get("required", []):
        if name not in args:
            errors.append(f"missing '{name}'")
    for name, value in args.items():
        spec = props.get(name)
        if spec is None:
            errors.append(f"unexpected '{name}'")
            continue
        py = _TYPES[spec["type"]]
        if not isinstance(value, py) or (spec["type"] == "integer" and isinstance(value, bool)):
            errors.append(f"'{name}' must be {spec['type']}")
            continue
        if "enum" in spec and value not in spec["enum"]:
            errors.append(f"'{name}' must be one of {spec['enum']}")
        if spec["type"] == "string" and len(value) > spec.get("maxLength", 10_000):
            errors.append(f"'{name}' too long")
        if spec["type"] == "string" and len(value) < spec.get("minLength", 0):
            errors.append(f"'{name}' too short")
    return errors
