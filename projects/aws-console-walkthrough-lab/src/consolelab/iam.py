"""Small IAM policy evaluator: explicit deny, permission boundary, identity policy, bucket policy, a few condition operators."""

from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatchcase


@dataclass
class Decision:
    allowed: bool
    layer: str
    reason: str
    sid: str = ""


def _list(v) -> list:
    return v if isinstance(v, list) else [v]


def _match(patterns, value: str) -> bool:
    return any(fnmatchcase(value.lower(), p.lower()) for p in _list(patterns))


def _cond_ok(cond: dict, ctx: dict) -> bool:
    for op, kv in (cond or {}).items():
        for key, want in kv.items():
            have = ctx.get(key)
            hit = have is not None and have in _list(want)
            if op == "StringEquals" and not hit:
                return False
            if op == "StringNotEquals" and hit:
                return False
    return True


def _applies(st: dict, action: str, resource: str, ctx: dict) -> bool:
    if "Action" in st and not _match(st["Action"], action):
        return False
    if "Resource" in st and not _match(st["Resource"], resource):
        return False
    return _cond_ok(st.get("Condition", {}), ctx)


def statements(policies: dict) -> list[tuple[str, dict]]:
    return [(name, st) for name, doc in policies.items() for st in doc["Statement"]]


def evaluate(role: dict, bucket_policy: dict | None, action: str, resource: str, ctx: dict) -> list[Decision]:
    """Layered verdicts in the order a console trainer walks them: explicit denies, boundary, identity allow."""
    out: list[Decision] = []
    docs = statements(role["policies"]) + [("bucket-policy", s) for s in (bucket_policy or {}).get("Statement", [])]
    for src, st in docs:
        if st.get("Effect") == "Deny" and _applies(st, action, resource, ctx):
            out.append(Decision(False, "explicit_deny", f"{src} statement {st.get('Sid', '?')} denies {action}", st.get("Sid", "")))
    if role.get("boundary"):
        ok = any(s["Effect"] == "Allow" and _applies(s, action, resource, ctx) for s in role["boundary"]["Statement"])
        out.append(Decision(ok, "boundary", "permission boundary allows it" if ok else f"permission boundary does not allow {action}"))
    allow = [(n, s) for n, s in statements(role["policies"]) if s["Effect"] == "Allow" and _applies(s, action, resource, ctx)]
    if allow:
        out.append(Decision(True, "identity", f"policy {allow[0][0]} statement {allow[0][1].get('Sid', '?')} allows {action}", allow[0][1].get("Sid", "")))
    else:
        out.append(Decision(False, "identity", f"no statement in the role's policies allows {action} on {resource}"))
    return out


def near_miss(role: dict, action: str, bucket_arn: str, object_arn: str) -> str:
    """Why the identity layer failed: 'object_arn' (bucket ARN only) or 'action' (resource right, action missing) or ''."""
    for _, st in statements(role["policies"]):
        if st["Effect"] != "Allow":
            continue
        res_ok = _match(st.get("Resource", "*"), object_arn)
        act_ok = _match(st.get("Action", "*"), action)
        if act_ok and not res_ok and _match(st.get("Resource", "*"), bucket_arn):
            return "object_arn"
    for _, st in statements(role["policies"]):
        if st["Effect"] == "Allow" and _match(st.get("Resource", "*"), bucket_arn) and not _match(st.get("Action", "*"), action):
            return "action"
    return ""
