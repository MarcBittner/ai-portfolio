"""Generate an authorization test matrix from the route table and the owner's policy, and render it as pytest."""
from __future__ import annotations

from gateway_appsec.policy import IDENTITIES, POLICY

CROSS_TENANT = ("team-a", "team-b")


def cases(routes: list[str]) -> list[dict]:
    out = []
    for r in routes:
        method, path = r.split(" ", 1)
        pol = POLICY.get((method, path))
        if pol is None:
            continue
        for ident, meta in IDENTITIES.items():
            out.append({"id": f"{ident} {r}", "identity": ident, "method": method, "path": path, "query": {},
                        "body": {"blob": ""} if path == "/cache/import" else {}, "expect_allow": meta["role"] in pol["allow"],
                        "kind": "matrix"})
        if pol.get("tenant_scoped"):
            out.append({"id": f"team-a reads team-b {r}", "identity": "team-a", "method": method, "path": path,
                        "query": {"team_id": CROSS_TENANT[1]}, "body": {}, "expect_allow": False, "kind": "cross-tenant"})
    return out


def render_pytest(cs: list[dict]) -> str:
    rows = ",\n".join(f"    ({c['identity']!r}, {c['method']!r}, {c['path']!r}, {c['query']!r}, {c['expect_allow']!r})"
                      for c in cs)
    return (
        "import pytest\nfrom client import call  # call(identity, method, path, query) -> HTTP status\n\n"
        f"CASES = [\n{rows},\n]\n\n\n"
        "@pytest.mark.parametrize(\"identity,method,path,query,expect_allow\", CASES)\n"
        "def test_access(identity, method, path, query, expect_allow):\n"
        "    allowed = call(identity, method, path, query) < 400\n"
        "    assert allowed == expect_allow\n")
