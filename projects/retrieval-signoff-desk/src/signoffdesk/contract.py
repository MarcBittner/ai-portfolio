"""The retrieval API: one function behind both the web service and the Lambda handler."""
import json
import time
import uuid

from . import retrieve

VERSION = "2026-12-01"
DEMO_KEY = "demo-agent-assist-key"
LIMIT, WINDOW = 20, 10.0
FIELDS = {"query", "caller_id", "mode", "top_k", "product", "include_superseded"}
_hits: dict[str, list[float]] = {}


class ApiError(Exception):
    def __init__(self, status, code, message, field=None):
        self.status, self.code, self.message, self.field = status, code, message, field


def allow(client, now):
    if len(_hits) > 2000:
        _hits.clear()
    recent = [t for t in _hits.get(client, []) if now - t < WINDOW]
    if len(recent) >= LIMIT:
        _hits[client] = recent
        return False
    _hits[client] = recent + [now]
    return True


def _validate(body):
    def bad(field, message):
        raise ApiError(422, "invalid_request", message, field)

    if not isinstance(body, dict):
        bad("body", "The body must be a JSON object.")
    for k in body:
        if k not in FIELDS:
            bad(k, f"Unknown field. A caller cannot send '{k}'.")
    q = body.get("query")
    if not isinstance(q, str) or not 1 <= len(q.strip()) <= 500:
        bad("query", "Send 1 to 500 characters.")
    who = body.get("caller_id")
    if not isinstance(who, str) or who not in retrieve.USERS:
        bad("caller_id", "Unknown caller.")
    if body.get("mode", "hybrid") not in ("keyword", "vector", "hybrid"):
        bad("mode", "Use keyword, vector or hybrid.")
    top_k = body.get("top_k", 3)
    if type(top_k) is not int or not 1 <= top_k <= 10:
        bad("top_k", "Use a whole number from 1 to 10.")
    product = body.get("product")
    if product is not None and not isinstance(product, str):
        bad("product", "Use a text value.")
    if not isinstance(body.get("include_superseded", False), bool):
        bad("include_superseded", "Use true or false.")
    return body


def handle(headers, raw, client="local", now=None, path_version="v1"):
    """Returns (status, response body). Errors all share one shape."""
    rid = uuid.uuid4().hex[:12]
    try:
        if path_version != "v1":
            raise ApiError(404, "unknown_version", "Only v1 is served.", "version")
        if {k.lower(): v for k, v in headers.items()}.get("x-api-key") != DEMO_KEY:
            raise ApiError(401, "unauthorized", "Send a valid X-Api-Key header.", "X-Api-Key")
        if not allow(client, time.monotonic() if now is None else now):
            raise ApiError(429, "rate_limited", f"More than {LIMIT} requests in {int(WINDOW)} seconds.")
        if len(raw) > 4000:
            raise ApiError(422, "invalid_request", "The body is too large.", "body")
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise ApiError(400, "malformed_json", "The body is not JSON.", "body") from None
        body = _validate(body)
        # Groups come from the server's directory, never from the request.
        groups = retrieve.USERS[body["caller_id"]]["groups"]
        results = retrieve.search(
            body["query"], groups, body.get("mode", "hybrid"), body.get("top_k", 3),
            body.get("product"), body.get("include_superseded", False),
        )
        return 200, {"request_id": rid, "api_version": VERSION, "grounded": bool(results), "results": results}
    except ApiError as e:
        error = {"code": e.code, "message": e.message, "field": e.field}
        return e.status, {"request_id": rid, "api_version": VERSION, "error": error}
