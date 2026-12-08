"""The access policy the owner says the gateway should enforce. The authz test generator compares reality to it."""
from __future__ import annotations

ADMIN, USER, ANON = "admin", "user", "anon"

POLICY: dict[tuple[str, str], dict] = {
    ("GET", "/v1/models"): {"allow": {ANON, USER, ADMIN}, "public_fields": {"data"}},
    ("POST", "/v1/chat/completions"): {"allow": {USER, ADMIN}},
    ("GET", "/spend/logs"): {"allow": {USER, ADMIN}, "tenant_scoped": True},
    ("POST", "/key/generate"): {"allow": {ADMIN}},
    ("GET", "/model/info"): {"allow": {USER, ADMIN}},
    ("POST", "/v1/images/describe"): {"allow": {USER, ADMIN}},
    ("POST", "/cache/import"): {"allow": {ADMIN}},
    ("GET", "/debug/logs"): {"allow": {USER, ADMIN}},
}

IDENTITIES = {
    "anon": {"role": ANON, "team": None, "authorization": None},
    "team-a": {"role": USER, "team": "team-a", "authorization": "Bearer sk-team-a-7f3c"},
    "team-b": {"role": USER, "team": "team-b", "authorization": "Bearer sk-team-b-91d2"},
    "admin": {"role": ADMIN, "team": "*", "authorization": "Bearer sk-admin-sample"},
}
