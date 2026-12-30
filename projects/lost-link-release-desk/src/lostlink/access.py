"""A deny-by-default check of a tailnet-style access policy (a simplified form, not Tailscale's full syntax)."""
from __future__ import annotations

SAMPLE = {
    "groups": {"group:field": ["ana", "ben"], "group:infra": ["cy"]},
    "acls": [
        {"src": ["tag:ci"], "dst": ["tag:station:8443"]},
        {"src": ["group:infra"], "dst": ["tag:station:22", "tag:control:443"]},
        {"src": ["group:field"], "dst": ["tag:station:443"]},
        {"src": ["tag:station"], "dst": ["tag:control:443"]},
        {"src": ["group:field"], "dst": ["*:*"]},
    ],
}

# (who, to what, port, should be allowed, the rule in words)
RULES = [
    ("tag:ci", "tag:station", 8443, True, "The build pipeline can push a release to stations"),
    ("tag:ci", "tag:station", 22, False, "The build pipeline gets no shell on stations"),
    ("cy", "tag:station", 22, True, "Infrastructure can open a shell to repair a station"),
    ("ana", "tag:station", 443, True, "Field staff can open a station's status page"),
    ("ana", "tag:station", 22, False, "Field staff get no shell on stations"),
    ("tag:station", "tag:control", 443, True, "Stations can report to the control desk"),
    ("tag:station", "tag:station", 22, False, "A stolen station cannot reach the others"),
    ("tag:station", "tag:vault", 8200, False, "A station cannot reach the secrets store"),
]


def _names(value, field: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ValueError(f"{field}: a list of text values")
    return value


def check(policy: object) -> dict:
    if not isinstance(policy, dict) or not isinstance(policy.get("acls"), list):
        raise ValueError('acls: the policy needs a list named "acls"')
    groups = policy.get("groups", {})
    if not isinstance(groups, dict):
        raise ValueError("groups: an object of group names to member lists")
    for name, members in groups.items():
        _names(members, f"groups.{name}")
    acls = []
    for n, rule in enumerate(policy["acls"], 1):
        if not isinstance(rule, dict):
            raise ValueError(f"acls rule {n}: an object with src and dst")
        acls.append((_names(rule.get("src"), f"acls rule {n} src"), _names(rule.get("dst"), f"acls rule {n} dst")))

    def matching(who: str, to: str, port: int) -> int | None:
        mine = {who, "*"} | {g for g, m in groups.items() if who in m}
        for n, (src, dst) in enumerate(acls, 1):
            if not mine.intersection(src):
                continue
            for d in dst:
                host, _, ports = d.rpartition(":")
                if host in (to, "*") and ports in (str(port), "*"):
                    return n
        return None

    rows = []
    for who, to, port, want, text in RULES:
        hit = matching(who, to, port)
        rows.append({"text": text, "from": who, "to": f"{to}:{port}", "want": want, "got": hit is not None,
                     "rule": hit, "ok": (hit is not None) == want})
    return {"rows": rows, "failed": sum(not r["ok"] for r in rows)}
