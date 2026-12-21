"""API Gateway REST proxy: route table, path parameters, 404/405, and 500 when a handler raises."""
from __future__ import annotations

import json
import re

from . import lambdas as L

ROUTES: list[tuple[str, str, str]] = [
    ("GET", "/devices", "list_devices"),
    ("POST", "/devices", "register_device"),
    ("GET", "/devices/{device_id}", "get_device"),
    ("PUT", "/devices/{device_id}/schedule", "put_schedule"),
]


def _pattern(path: str) -> re.Pattern:
    return re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", path) + "$")


def invoke(method: str, path: str, body: str | None, ctx: L.Context) -> dict:
    allowed = []
    for m, tmpl, fn in ROUTES:
        match = _pattern(tmpl).match(path)
        if not match:
            continue
        if m != method:
            allowed.append(m)
            continue
        event = {"httpMethod": method, "path": path, "resource": tmpl, "pathParameters": match.groupdict(), "body": body}
        try:
            return getattr(L, fn)(event, ctx)
        except Exception as exc:
            return {"statusCode": 500, "headers": {}, "body": json.dumps({"error": "internal", "detail": type(exc).__name__})}
    if allowed:
        return {"statusCode": 405, "headers": {"allow": ",".join(allowed)}, "body": json.dumps({"error": "method not allowed"})}
    return {"statusCode": 404, "headers": {}, "body": json.dumps({"error": "no route"})}
