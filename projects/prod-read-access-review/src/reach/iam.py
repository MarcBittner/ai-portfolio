"""Identity-policy evaluation in AWS's published order: explicit deny, then allow, else implicit deny.
https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html"""
import json
import re
from datetime import datetime

LIMIT = 4000
DATE_OPS = {"DateLessThan": lambda a, b: a < b, "DateLessThanEquals": lambda a, b: a <= b,
            "DateGreaterThan": lambda a, b: a > b, "DateGreaterThanEquals": lambda a, b: a >= b}
TEXT_OPS = {"StringEquals": (False, False), "StringNotEquals": (True, False),
            "StringLike": (False, True), "StringNotLike": (True, True)}
KEYS = {"Effect", "Action", "NotAction", "Resource", "NotResource", "Condition", "Sid"}


class PolicyError(ValueError):
    pass


def _list(v, what):
    v = [v] if isinstance(v, str) else v
    if not isinstance(v, list) or not v or not all(isinstance(x, str) for x in v):
        raise PolicyError(f"{what} must be a text or a list of texts.")
    return v


def _when(text):
    try:
        t = datetime.fromisoformat(text)
    except ValueError:
        raise PolicyError(f"Not a date this page can read: {text[:40]}") from None
    if t.tzinfo is None:
        raise PolicyError("A date needs a time zone, for example 2027-03-01T00:00:00Z.")
    return t


def wildcard(pattern, value, fold=False):
    rx = "".join(".*" if c == "*" else "." if c == "?" else re.escape(c) for c in pattern)
    return re.fullmatch(rx, value, re.IGNORECASE | re.DOTALL if fold else re.DOTALL) is not None


def parse(text):
    if len(text) > LIMIT:
        raise PolicyError(f"The policy is longer than {LIMIT} characters.")
    try:
        doc = json.loads(text)
    except (ValueError, RecursionError):
        raise PolicyError("This is not valid JSON.") from None
    if not isinstance(doc, dict) or "Statement" not in doc:
        raise PolicyError("A policy is an object with a Statement.")
    statements = doc["Statement"] if isinstance(doc["Statement"], list) else [doc["Statement"]]
    if not statements:
        raise PolicyError("The policy has no statement.")
    for s in statements:
        if not isinstance(s, dict) or set(s) - KEYS:
            raise PolicyError("A statement here may hold only Sid, Effect, Action, Resource and Condition.")
        if s.get("Effect") not in ("Allow", "Deny"):
            raise PolicyError("Effect must be Allow or Deny.")
        for one, other in (("Action", "NotAction"), ("Resource", "NotResource")):
            if (one in s) == (other in s):
                raise PolicyError(f"A statement needs exactly one of {one} and {other}.")
            key = one if one in s else other
            if any("${" in v for v in _list(s[key], key)):
                raise PolicyError("Policy variables are not supported on this page.")
        conditions = s.get("Condition", {})
        if not isinstance(conditions, dict):
            raise PolicyError("Condition must be an object.")
        for op, pairs in conditions.items():
            base = op.removesuffix("IfExists")
            if base not in DATE_OPS and base not in TEXT_OPS:
                raise PolicyError(f"This page does not evaluate the condition {op[:40]}, so it gives no answer.")
            if not isinstance(pairs, dict):
                raise PolicyError("A condition lists a key and its value.")
            for value in pairs.values():
                for v in _list(value, "A condition value"):
                    if base in DATE_OPS:
                        _when(v)
    return {"Version": doc.get("Version", "2012-10-17"), "Statement": statements}


def _condition(op, key, wanted, context):
    base = op.removesuffix("IfExists")
    negated = base in TEXT_OPS and TEXT_OPS[base][0]
    have = next((v for k, v in context.items() if k.lower() == key.lower()), None)
    if have is None:
        return op.endswith("IfExists") or negated
    wanted = _list(wanted, "A condition value")
    if base in DATE_OPS:
        return any(DATE_OPS[base](_when(have), _when(w)) for w in wanted)
    hit = any(wildcard(w, have) if TEXT_OPS[base][1] else w == have for w in wanted)
    return hit != negated


def _matches(statement, action, resource, context):
    for key, negated, value, fold in (("Action", "NotAction", action, True), ("Resource", "NotResource", resource, False)):
        patterns = _list(statement[key if key in statement else negated], key)
        if any(wildcard(p, value, fold) for p in patterns) != (key in statement):
            return False
    return all(_condition(op, k, v, context)
               for op, pairs in statement.get("Condition", {}).items() for k, v in pairs.items())


def evaluate(policies, action, resource, context=None):
    hits = [s["Effect"] for p in policies for s in p["Statement"] if _matches(s, action, resource, context or {})]
    if "Deny" in hits:
        return "explicit deny"
    return "allow" if "Allow" in hits else "implicit deny"


def beyond_connect(policy):
    """Allow statements that hand out more than the one database sign-in action."""
    out = []
    for s in policy["Statement"]:
        if s["Effect"] != "Allow":
            continue
        if "NotAction" in s:
            out.append("everything except " + ", ".join(_list(s["NotAction"], "NotAction")))
        else:
            out += [a for a in _list(s["Action"], "Action") if a.lower() not in ("rds-db:connect", "rds-db:*")]
    return out
