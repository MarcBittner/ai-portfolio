STR = {"type": "string"}
INT = {"type": "integer"}
DATE = {"type": "string", "format": "date"}

REASON = {
    "type": "object",
    "required": ["code", "effect", "detail"],
    "properties": {"code": STR, "effect": {"type": "string", "enum": ["deny", "refer"]}, "detail": STR},
}
DECISION = {
    "type": "object",
    "nullable": True,
    "required": ["outcome", "reasons", "rule_version", "stale"],
    "properties": {
        "outcome": {"type": "string", "enum": ["approved", "denied", "referred"]},
        "reasons": {"type": "array", "items": REASON},
        "rule_version": STR,
        "stale": {"type": "boolean"},
    },
}
APPLICATION_V1 = {
    "type": "object",
    "required": ["id", "legacy_id", "name", "dob", "country", "visa_class", "status"],
    "properties": {
        "id": INT, "legacy_id": STR, "name": STR, "dob": DATE, "country": STR, "visa_class": STR,
        "status": {"type": "string", "enum": ["P", "A", "D", "R"]},
    },
}
APPLICATION_V2 = {
    "type": "object",
    "required": ["id", "legacy_id", "applicant", "country", "category", "status", "filed_on", "decision"],
    "properties": {
        "id": INT,
        "legacy_id": STR,
        "applicant": {
            "type": "object",
            "required": ["given_name", "family_name", "birth_date"],
            "properties": {"given_name": STR, "family_name": STR, "birth_date": DATE},
        },
        "country": STR,
        "category": STR,
        "status": {"type": "string", "enum": ["pending", "approved", "denied", "referred"]},
        "filed_on": DATE,
        "decision": DECISION,
    },
}
PAGE_V1 = {"type": "object", "required": ["items"], "properties": {"items": {"type": "array", "items": APPLICATION_V1}}}
PAGE_V2 = {
    "type": "object",
    "required": ["items", "next_cursor"],
    "properties": {
        "items": {"type": "array", "items": APPLICATION_V2},
        "next_cursor": {"type": "integer", "nullable": True},
    },
}
ERROR_V2 = {
    "type": "object",
    "required": ["error"],
    "properties": {"error": {"type": "object", "required": ["code", "message"],
                              "properties": {"code": STR, "message": STR}}},
}
ADJUDICATE_V2 = {
    "type": "object",
    "required": ["application", "created"],
    "properties": {"application": APPLICATION_V2, "created": {"type": "boolean"}},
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
    page, item = (PAGE_V1, APPLICATION_V1) if v1 else (PAGE_V2, APPLICATION_V2)
    ok = lambda s: {"200": {"description": "OK", "content": {"application/json": {"schema": s}}}}  # noqa: E731
    paths = {
        f"/api/{version}/applications": {"get": {"summary": "List applications", "responses": ok(page)}},
        f"/api/{version}/applications/{{id}}": {"get": {"summary": "One application", "responses": ok(item)}},
    }
    if not v1:
        paths["/api/v2/applications/{id}/adjudicate"] = {
            "post": {"summary": "Run the rules and record the decision", "responses": ok(ADJUDICATE_V2)}
        }
    info = {"title": "Application adjudication API", "version": "1.0.0" if v1 else "2.0.0"}
    if v1:
        info["x-deprecated"] = "Sunset 2027-06-30. Use /api/v2."
    return {"openapi": "3.0.3", "info": info, "paths": paths}
