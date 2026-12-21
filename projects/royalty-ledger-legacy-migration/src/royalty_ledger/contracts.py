STR = {"type": "string"}
INT = {"type": "integer"}

STATEMENT_V1 = {
    "type": "object",
    "required": ["id", "owner", "period", "amount", "status"],
    "properties": {
        "id": INT, "owner": STR, "period": STR, "amount": STR, "status": {"type": "string", "enum": ["P", "H", "E"]},
    },
}
RUN = {
    "type": "object",
    "required": ["id", "rule_version", "stale"],
    "properties": {"id": INT, "rule_version": STR, "stale": {"type": "boolean"}},
}
STATEMENT_V2 = {
    "type": "object",
    "required": ["id", "owner", "period", "amount", "status", "usage_count", "run"],
    "properties": {
        "id": INT,
        "owner": STR,
        "period": STR,
        "amount": {"type": "object", "required": ["cents", "currency"], "properties": {"cents": INT, "currency": STR}},
        "status": {"type": "string", "enum": ["paid", "held", "escrow"]},
        "usage_count": INT,
        "run": RUN,
    },
}
PAGE_V1 = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": STATEMENT_V1}}}
PAGE_V2 = {
    "type": "object",
    "required": ["items", "next_cursor"],
    "properties": {
        "items": {"type": "array", "items": STATEMENT_V2},
        "next_cursor": {"type": "integer", "nullable": True},
    },
}
ERROR_V2 = {
    "type": "object",
    "required": ["error"],
    "properties": {
        "error": {"type": "object", "required": ["code", "message"], "properties": {"code": STR, "message": STR}},
    },
}


def validate(schema: dict, value, path: str = "$") -> list[str]:
    if value is None:
        return [] if schema.get("nullable") else [f"{path}: null not allowed"]
    kind = schema.get("type")
    checks = {"string": str, "integer": int, "boolean": bool, "array": list, "object": dict}
    py = checks[kind]
    if not isinstance(value, py) or (kind == "integer" and isinstance(value, bool)):
        return [f"{path}: expected {kind}, got {type(value).__name__}"]
    errors: list[str] = []
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} not in {schema['enum']}")
    if kind == "object":
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}.{key}: missing")
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                errors += validate(sub, value[key], f"{path}.{key}")
    if kind == "array":
        for i, item in enumerate(value):
            errors += validate(schema["items"], item, f"{path}[{i}]")
    return errors


def openapi(version: str) -> dict:
    v1 = version == "v1"
    page, item = (PAGE_V1, STATEMENT_V1) if v1 else (PAGE_V2, STATEMENT_V2)
    ok = lambda s: {"200": {"description": "OK", "content": {"application/json": {"schema": s}}}}  # noqa: E731
    paths = {
        f"/api/{version}/statements": {"get": {"summary": "List statement lines", "responses": ok(page)}},
        f"/api/{version}/statements/{{id}}": {"get": {"summary": "One statement line", "responses": ok(item)}},
    }
    info = {"title": "Royalty statements API", "version": "1.0.0" if v1 else "2.0.0"}
    if v1:
        info["x-deprecated"] = "Sunset 2027-06-30. Use /api/v2."
    return {"openapi": "3.0.3", "info": info, "paths": paths}
