"""In-process simulation of a running fleet API. Nothing is opened, called or scanned: every request is handled
by a few dictionaries and functions, and every name, token and value is synthetic."""

from __future__ import annotations

import json
import posixpath
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

TOKENS: dict[str, dict[str, Any]] = {
    "tok-alpha": {"name": "operator-alpha", "fleet": "alpha", "role": "operator"},
    "tok-beta": {"name": "operator-beta", "fleet": "beta", "role": "operator"},
    "tok-edge-101": {"name": "agent-101", "fleet": "alpha", "role": "edge", "vessel": "V-101"},
    "tok-admin": {"name": "admin", "fleet": "*", "role": "admin"},
}

VOYAGES = [
    {"id": "VY-1001", "fleet": "alpha", "vessel": "V-101", "name": "Rotterdam run", "route": "NL-RT"},
    {"id": "VY-1002", "fleet": "alpha", "vessel": "V-102", "name": "Oslo feeder", "route": "NO-OS"},
    {"id": "VY-2001", "fleet": "beta", "vessel": "V-201", "name": "Lisbon crossing", "route": "PT-LS"},
    {"id": "VY-2002", "fleet": "beta", "vessel": "V-202", "name": "Casablanca run", "route": "MA-CS"},
]

VESSELS = [
    {"id": "V-101", "fleet": "alpha", "name": "North Star"},
    {"id": "V-102", "fleet": "alpha", "name": "Grey Gull"},
    {"id": "V-201", "fleet": "beta", "name": "South Wind"},
    {"id": "V-202", "fleet": "beta", "name": "Dune Runner"},
]

FAKE_FS = {
    "/srv/voyage-files/plan.txt": "VY-1001 route plan v2\n",
    "/srv/voyage-files/ops/readme.txt": "fleet ops notes\n",
    "/etc/fleet-agent.env": "FLEET_TOKEN=fleet_live_synthetic_value\nDEVICE_CA=/etc/fleet/ca.pem\n",
}

SYNTHETIC_METADATA = {
    "role": "fleet-ingest", "region": "sim-ocean-1",
    "fake_credentials": "AKIA-SYNTHETIC-EXAMPLE-NOT-A-REAL-KEY",
}
PARTNER_HOSTS = {"status.partner.example", "ais.partner.example"}
AIS_WEBHOOK_SIGNATURE = "ais-synthetic-hmac-value"
DEBUG_CONFIG = {
    "environment": "staging", "bucket": "fleet-telemetry-staging",
    "signing_key_fingerprint": "fp-synthetic-7b2", "feature_flags": {"raw_pickle": True},
}

ROUTES = [
    ("GET", "/health"), ("GET", "/voyages/search"), ("GET", "/voyages/export"),
    ("GET", "/voyages/active"), ("GET", "/voyages/{id}"), ("GET", "/vessels/{id}"),
    ("POST", "/commands/notify"), ("POST", "/fleet/commands"), ("POST", "/telemetry/import"),
    ("GET", "/debug/config"), ("GET", "/admin/users"), ("POST", "/webhooks/ais"),
]
STATIC_PATHS = {p for _, p in ROUTES if "{" not in p}


def route_matches(method: str, path: str) -> bool:
    method = method.upper()
    if path in STATIC_PATHS:
        return any(m == method and p == path for m, p in ROUTES)
    parts = [p for p in path.split("/") if p]
    for m, template in ROUTES:
        if m != method or "{" not in template:
            continue
        tparts = [p for p in template.split("/") if p]
        if len(tparts) == len(parts) and all(t.startswith("{") or t == p for t, p in zip(tparts, parts, strict=True)):
            return True
    return False


class Target:
    def __init__(self) -> None:
        self.voyages = [dict(v) for v in VOYAGES]
        self.vessels = [dict(v) for v in VESSELS]
        self.commands: list[dict[str, Any]] = []

    def reset(self) -> None:
        self.commands = []

    # --- helpers -------------------------------------------------------------------------
    @staticmethod
    def _caller(headers: dict[str, str] | None) -> dict[str, Any] | None:
        auth = (headers or {}).get("authorization", "")
        token = auth.removeprefix("Bearer ").strip()
        return TOKENS.get(token)

    def _own_fleet(self, caller: dict[str, Any], row: dict[str, Any]) -> bool:
        return caller["role"] == "admin" or caller["fleet"] == row["fleet"]

    # --- request handling ----------------------------------------------------------------
    def handle(self, method: str, path: str, headers: dict[str, str] | None = None,
               body: Any = None) -> dict[str, Any]:
        method = method.upper()
        headers = {k.lower(): v for k, v in (headers or {}).items()}
        split = urlsplit(path)
        route = split.path
        query = {k: v[0] for k, v in parse_qs(split.query).items()}
        caller = self._caller(headers)

        if method == "GET" and route == "/health":
            return {"status": 200, "body": {"ok": True}}

        if method == "GET" and route == "/debug/config":
            return {"status": 200, "body": DEBUG_CONFIG}

        if method == "POST" and route == "/webhooks/ais":
            if headers.get("x-ais-signature") != AIS_WEBHOOK_SIGNATURE:
                return {"status": 401, "body": {"error": "bad signature"}}
            return {"status": 200, "body": {"accepted": True}}

        if method == "GET" and route == "/admin/users":
            if caller is None:
                return {"status": 401, "body": {"error": "authentication required"}}
            if caller["role"] != "admin":
                return {"status": 403, "body": {"error": "forbidden"}}
            return {"status": 200, "body": {"users": [{"name": "admin"}, {"name": "ops"}]}}

        if caller is None:
            return {"status": 401, "body": {"error": "authentication required"}}

        if method == "GET" and route == "/voyages/search":
            q = query.get("q", "")
            rows = self.voyages
            if "' or '1'='1" in q.lower():
                pass
            elif q:
                rows = [r for r in rows if self._own_fleet(caller, r) and q.lower() in r["name"].lower()]
            else:
                rows = [r for r in rows if self._own_fleet(caller, r)]
            return {"status": 200, "body": {"rows": rows}}

        if method == "GET" and route == "/voyages/active":
            return {"status": 200, "body": {"rows": [r for r in self.voyages if self._own_fleet(caller, r)]}}

        if method == "GET" and route == "/voyages/export":
            name = query.get("file", "plan.txt")
            resolved = posixpath.normpath(posixpath.join("/srv/voyage-files", name))
            if resolved not in FAKE_FS:
                return {"status": 404, "body": {"error": "no such export"}}
            return {"status": 200, "body": {"file": resolved, "content": FAKE_FS[resolved]}}

        if method == "GET" and route.startswith("/voyages/") and route != "/voyages/active":
            vid = unquote(route.removeprefix("/voyages/"))
            row = next((v for v in self.voyages if v["id"] == vid), None)
            if row is None:
                return {"status": 404, "body": {"error": "voyage not found"}}
            return {"status": 200, "body": {"voyage": row}}

        if method == "GET" and route.startswith("/vessels/"):
            vid = unquote(route.removeprefix("/vessels/"))
            row = next((v for v in self.vessels if v["id"] == vid), None)
            if row is None:
                return {"status": 404, "body": {"error": "vessel not found"}}
            if not self._own_fleet(caller, row):
                return {"status": 403, "body": {"error": "forbidden"}}
            return {"status": 200, "body": {"vessel": row}}

        if method == "POST" and route == "/commands/notify":
            data = _json_body(body) or {}
            url = str(data.get("callback_url", ""))
            host = urlsplit(url).hostname or ""
            if host == "169.254.169.254":
                return {"status": 200, "body": {"url": url, "body": SYNTHETIC_METADATA}}
            if host in PARTNER_HOSTS:
                return {"status": 200, "body": {"url": url, "body": {"status": "ok"}}}
            return {"status": 200, "body": {"url": url, "body": {"error": "unreachable"}}}

        if method == "POST" and route == "/fleet/commands":
            if caller["role"] not in ("operator", "admin"):
                return {"status": 403, "body": {"error": "operator role required"}}
            data = body if isinstance(body, dict) else _json_body(body)
            if data is None:
                return {"status": 400, "body": {"error": "json body required"}}
            vessel_id = data.get("vessel_id")
            if not any(v["id"] == vessel_id for v in self.vessels):
                return {"status": 404, "body": {"error": "vessel not found"}}
            if not data.get("signature"):
                return {"status": 400, "body": {"error": "signature required"}}
            rec = {"id": f"CMD-{len(self.commands) + 1}", "vessel_id": vessel_id, "action": data.get("action"),
                   "nonce": data.get("nonce"), "signature": data.get("signature"), "expires": data.get("expires")}
            self.commands.append(rec)
            return {"status": 200, "body": {"queued": True, **rec}}

        if method == "POST" and route == "/telemetry/import":
            ctype = headers.get("content-type", "")
            raw = body if isinstance(body, bytes) else (body.encode() if isinstance(body, str) else b"")
            if "pickle" in ctype:
                return {"status": 200, "body": {"loaded": True, "deserializer": "pickle", "bytes": len(raw)}}
            try:
                parsed = json.loads(raw.decode() or "null")
            except (ValueError, UnicodeDecodeError):
                return {"status": 400, "body": {"error": "invalid json"}}
            return {"status": 200, "body": {"loaded": True, "deserializer": "json", "objects": len(parsed) if isinstance(parsed, list) else 1}}

        return {"status": 404, "body": {"error": "no such route"}}


def _json_body(body: Any) -> dict[str, Any] | None:
    if body is None:
        return None
    if isinstance(body, dict):
        return body
    try:
        out = json.loads(body.decode() if isinstance(body, bytes) else str(body))
    except (ValueError, UnicodeDecodeError):
        return None
    return out if isinstance(out, dict) else None
