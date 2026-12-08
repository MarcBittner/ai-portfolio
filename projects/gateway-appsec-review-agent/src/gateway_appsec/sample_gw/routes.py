import json
from dataclasses import dataclass, field

from gateway_appsec.sample_gw import net, tools
from gateway_appsec.sample_gw.auth import authenticate
from gateway_appsec.sample_gw.store import Store

HOST = "gateway.sample.internal"
ROUTES: dict[tuple[str, str], tuple] = {}
LOG: list[str] = []


@dataclass
class Response:
    status: int
    body: str
    headers: dict = field(default_factory=lambda: {"content-type": "application/json"})


def route(method: str, path: str, public: bool = False, admin: bool = False):
    def deco(fn):
        ROUTES[(method, path)] = (fn, public, admin)
        return fn
    return deco


def _j(status: int, obj) -> Response:
    return Response(status, json.dumps(obj))


@route("GET", "/health", public=True)
def health(gw, ident, query, body):
    return _j(200, {"ok": True})


@route("GET", "/v1/models", public=True)
def list_models(gw, ident, query, body):
    return _j(200, {"data": [{"id": "gpt-mini"}, {"id": "claude-lite"}]})


@route("POST", "/v1/chat/completions")
def chat(gw, ident, query, body):
    msg = tools.simulated_model(body.get("messages", []))
    if "tool" in msg and body.get("tools", True):
        return _j(200, {"choices": [{"message": {"tool_call": msg["tool"],
                                                 "tool_result": tools.run_tool(msg["tool"], msg["args"])}}]})
    return _j(200, {"choices": [{"message": {"content": msg.get("text", "tool call suppressed")}}]})


@route("GET", "/spend/logs")
def spend_logs(gw, ident, query, body):
    team = query.get("team_id") or ident["team"]
    rows = gw.store.spend_for(team)
    return _j(200, {"team": team, "rows": [dict(zip(("team", "model", "usd", "note"), r, strict=True)) for r in rows]})


@route("POST", "/key/generate")
def key_generate(gw, ident, query, body):
    try:
        key = gw.store.mint_key(body.get("team", ident["team"]), body.get("role", "user"))
    except ValueError as e:
        return _j(429, {"error": str(e)})
    return _j(200, {"key": key, "team": body.get("team", ident["team"]), "role": body.get("role", "user")})


@route("GET", "/model/info")
def model_info(gw, ident, query, body):
    try:
        rows = gw.store.model_info(query.get("model", ""))
    except Exception as e:
        return _j(500, {"error": f"{type(e).__name__}: {e}"})
    return _j(200, {"rows": [list(r) for r in rows]})


@route("POST", "/v1/images/describe")
def describe_image(gw, ident, query, body):
    try:
        data = net.fetch(str(body.get("image_url", "")))
    except ValueError as e:
        return _j(400, {"error": str(e)})
    return _j(200, {"description": f"fetched {len(data)} bytes", "preview": data[:200]})


@route("POST", "/cache/import", admin=True)
def cache_import(gw, ident, query, body):
    try:
        return _j(200, {"loaded": repr(gw.store.load_cached(body.get("blob", "")))[:80]})
    except Exception as e:
        return _j(400, {"error": type(e).__name__})


@route("GET", "/debug/logs")
def debug_logs(gw, ident, query, body):
    return _j(200, {"lines": LOG[-50:]})


@route("GET", "/internal/metrics", admin=True)
def metrics(gw, ident, query, body):
    return _j(200, {"requests": len(LOG)})


class SampleGateway:
    def __init__(self) -> None:
        self.store = Store()
        LOG.clear()

    def handle(self, host: str, method: str, path: str, headers: dict | None = None,
               query: dict | None = None, body: dict | None = None) -> Response:
        headers = {k.lower(): v for k, v in (headers or {}).items()}
        if host != HOST:
            return _j(404, {"error": "unknown host"})
        entry = ROUTES.get((method, path))
        if not entry:
            return _j(404, {"error": "no route"})
        fn, public, admin = entry
        LOG.append(f"{method} {path} authorization={headers.get('authorization')}")
        ident = authenticate(headers, self.store)
        if not public and ident is None:
            return _j(401, {"error": "missing or invalid key"})
        if admin and ident and ident["role"] != "admin":
            return _j(403, {"error": "admin only"})
        return fn(self, ident, query or {}, body or {})


