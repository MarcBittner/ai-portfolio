"""Which layer stops an AWS call: service control policy, permissions boundary or permission set.

Covers Effect, Action/NotAction, Resource and the string conditions on aws:RequestedRegion. Anything
else in a statement makes the answer "cannot decide" instead of a guess.
"""

import json
import re

REGION_OPS = {"StringEquals", "StringNotEquals"}

SAMPLE = {
    "scp": json.dumps({"Version": "2012-10-17", "Statement": [
        {"Sid": "AllowAll", "Effect": "Allow", "Action": "*", "Resource": "*"},
        {"Sid": "OnlyGovWest", "Effect": "Deny", "NotAction": ["iam:*", "sts:*"], "Resource": "*",
         "Condition": {"StringNotEquals": {"aws:RequestedRegion": "us-gov-west-1"}}}]}, indent=2),
    "permission_set": json.dumps({"Version": "2012-10-17", "Statement": [
        {"Sid": "WorkSpacesHelp", "Effect": "Allow", "Action": ["workspaces:Describe*", "workspaces:RebootWorkspaces", "workspaces:RebuildWorkspaces"], "Resource": "*"}]}, indent=2),
    "boundary": "",
    "action": "workspaces:RebuildWorkspaces",
    "resource": "arn:aws-us-gov:workspaces:us-gov-east-1:111111111111:workspace/ws-example",
    "region": "us-gov-east-1",
}


def _list(value):
    return value if isinstance(value, list) else [value]


def _match(pattern, value, fold=False):
    regex = re.escape(str(pattern)).replace(r"\*", ".*").replace(r"\?", ".")
    return re.fullmatch(regex, value, re.IGNORECASE if fold else 0) is not None


def _parse(name, text):
    try:
        doc = json.loads(text)
        statements = _list(doc["Statement"])
        assert all(isinstance(s, dict) and s.get("Effect") in ("Allow", "Deny") for s in statements)
        assert all(("Action" in s or "NotAction" in s) and "Resource" in s for s in statements)
    except (ValueError, KeyError, TypeError, AssertionError):
        raise ValueError(f"{name}: not a policy document with Statement, Effect, Action and Resource") from None
    return statements


def _applies(statement, action, resource, region):
    """True, False, or None when a condition is outside what this desk reads."""
    if "Action" in statement:
        if not any(_match(p, action, True) for p in _list(statement["Action"])):
            return False
    elif any(_match(p, action, True) for p in _list(statement["NotAction"])):
        return False
    if not any(_match(p, resource) for p in _list(statement["Resource"])):
        return False
    conditions = statement.get("Condition", {})
    if not isinstance(conditions, dict):
        return None
    for op, pairs in conditions.items():
        if op not in REGION_OPS or not isinstance(pairs, dict) or set(pairs) != {"aws:RequestedRegion"}:
            return None
        hit = region in _list(pairs["aws:RequestedRegion"])
        if hit != (op == "StringEquals"):
            return False
    return True


OWNERS = {
    "Service control policy": "An organization guardrail. Escalate to a senior engineer; a permission set cannot override it.",
    "Permissions boundary": "The ceiling on the role. Escalate to whoever owns the boundary.",
    "Permission set": "The grant itself. Add exactly this action on this resource, with approval, then reprovision the permission set.",
}


def trace(scp, permission_set, action, resource, region, boundary=""):
    if not re.fullmatch(r"[a-z0-9-]+:[A-Za-z0-9]+", action):
        raise ValueError("action: write one action as service:Name")
    if not resource or not region:
        raise ValueError("resource and region: both are needed")
    layers = [("Service control policy", _parse("scp", scp))]
    if boundary.strip():
        layers.append(("Permissions boundary", _parse("boundary", boundary)))
    layers.append(("Permission set", _parse("permission_set", permission_set)))
    rows = []
    for name, statements in layers:
        hits = [(s, _applies(s, action, resource, region)) for s in statements]
        label = [s.get("Sid", "(no Sid)") for s, hit in hits if hit is not False]
        denies = [hit for s, hit in hits if s["Effect"] == "Deny"]
        allows = [hit for s, hit in hits if s["Effect"] == "Allow"]
        if True in denies:
            state = "explicit deny"
        elif None in denies:
            state = "cannot decide"
        elif True in allows:
            state = "allows"
        elif None in allows:
            state = "cannot decide"
        else:
            state = "no allow"
        rows.append({"layer": name, "state": state, "statements": label})
    for wanted, verdict in (("explicit deny", "DENIED"), ("no allow", "DENIED"), ("cannot decide", "CANNOT DECIDE")):
        stopper = next((r for r in rows if r["state"] == wanted), None)
        if stopper:
            fix = OWNERS[stopper["layer"]] if verdict == "DENIED" else "A condition here is beyond this desk. Use the IAM policy simulator."
            return {"verdict": verdict, "layer": stopper["layer"], "why": wanted, "fix": fix, "layers": rows}
    return {"verdict": "ALLOWED", "layer": None, "why": "every layer allows it", "fix": "If the call still fails, check the resource policy and the session in use.", "layers": rows}
