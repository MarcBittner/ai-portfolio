"""Published contracts, a response validator and the compatibility gate that guards a version."""

import copy

NAME = {"type": "string"}
STATUS = {"type": "string", "enum": ["pending", "approved", "denied", "referred"]}

SCHEMAS = {
    "v1": {
        "type": "object",
        "required": ["id", "reference", "applicant_name", "status"],
        "properties": {"id": {"type": "integer"}, "reference": NAME, "applicant_name": NAME, "status": STATUS},
    },
    "v2": {
        "type": "object",
        "required": ["id", "reference", "applicant", "category", "status", "stay_days", "decision_reasons"],
        "properties": {
            "id": {"type": "integer"},
            "reference": NAME,
            "applicant": {
                "type": "object",
                "required": ["given_name", "family_name", "birth_date"],
                "properties": {"given_name": NAME, "family_name": NAME, "birth_date": NAME},
            },
            "category": {"type": "string", "enum": ["B1", "B2", "F1"]},
            "status": STATUS,
            "stay_days": {"type": "integer"},
            "decision_reasons": {"type": "array", "items": NAME},
        },
    },
}

INTAKE = {
    "type": "object",
    "required": ["given_name", "family_name", "birth_date", "category", "stay_days"],
    "properties": {
        "given_name": NAME,
        "family_name": NAME,
        "birth_date": NAME,
        "category": {"type": "string", "enum": ["B1", "B2", "F1"]},
        "stay_days": {"type": "integer"},
    },
}

TYPES = {"object": dict, "array": list, "string": str, "integer": int}


def validate(value, schema, path="$") -> list[str]:
    if not isinstance(value, TYPES[schema["type"]]) or isinstance(value, bool):
        return [f"{path}: expected {schema['type']}"]
    if "enum" in schema and value not in schema["enum"]:
        return [f"{path}: {value!r} is not one of {schema['enum']}"]
    errors = []
    if schema["type"] == "object":
        errors += [f"{path}.{k}: required" for k in schema.get("required", []) if k not in value]
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                errors += validate(value[key], sub, f"{path}.{key}")
    if schema["type"] == "array":
        for i, item in enumerate(value):
            errors += validate(item, schema["items"], f"{path}[{i}]")
    return errors


def breaking_changes(old: dict, new: dict, path="$") -> list[str]:
    """What a response schema change does to a partner who already integrated."""
    if old["type"] != new["type"]:
        return [f"{path}: type {old['type']} became {new['type']}"]
    found = []
    if "enum" in old:
        added = [v for v in new.get("enum", []) if v not in old["enum"]]
        if added or "enum" not in new:
            found.append(f"{path}: partners can now receive new values {added or 'of any kind'}")
    for key, sub in old.get("properties", {}).items():
        if key not in new.get("properties", {}):
            found.append(f"{path}.{key}: removed")
            continue
        if key in old.get("required", []) and key not in new.get("required", []):
            found.append(f"{path}.{key}: no longer guaranteed")
        found += breaking_changes(sub, new["properties"][key], f"{path}.{key}")
    if "items" in old:
        found += breaking_changes(old["items"], new["items"], f"{path}[]")
    return found


def proposals() -> dict:
    add = copy.deepcopy(SCHEMAS["v2"])
    add["properties"]["office"] = NAME
    rename = copy.deepcopy(SCHEMAS["v2"])
    rename["properties"]["visa_class"] = rename["properties"].pop("category")
    enum = copy.deepcopy(SCHEMAS["v2"])
    enum["properties"]["status"]["enum"].append("withdrawn")
    return {"add an office field": add, "rename category to visa_class": rename, "add a withdrawn status": enum}


def openapi(version: str) -> dict:
    ref = f"#/components/schemas/Application_{version}"
    ok = {"description": "OK", "content": {"application/json": {"schema": {"$ref": ref}}}}
    page = {
        "type": "object",
        "properties": {
            "items": {"type": "array", "items": {"$ref": ref}},
            "next": {"type": "integer", "nullable": True},
        },
    }
    listed = {"description": "OK", "content": {"application/json": {"schema": page}}}
    paths = {
        "/applications": {"get": {"summary": "List, cursor paged with ?after=&limit=", "responses": {"200": listed}}},
        "/applications/{id}": {"get": {"summary": "One application", "responses": {"200": ok}}},
    }
    if version == "v2":
        paths["/applications"]["post"] = {
            "summary": "File an application. Idempotency-Key header required.",
            "requestBody": {"content": {"application/json": {"schema": INTAKE}}},
            "responses": {"201": ok, "200": ok, "409": {"description": "Key reused with a different body"}},
        }
        paths["/applications/{id}/adjudicate"] = {
            "post": {
                "summary": "Decide. If-Match header required.",
                "responses": {"200": ok, "412": {"description": "Stale ETag"}},
            }
        }
    return {
        "openapi": "3.0.3",
        "info": {"title": "Adjudication partner API", "version": version},
        "servers": [{"url": f"/partner/{version}"}],
        "paths": paths,
        "components": {"schemas": {f"Application_{version}": SCHEMAS[version]}},
    }
