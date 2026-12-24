"""The part of AWS policy evaluation this tool needs. In doubt it assumes the attacker gets through."""
import re
from functools import lru_cache


def many(value) -> list:
    return value if isinstance(value, list) else [] if value is None else [value]


@lru_cache(4096)
def _pattern(glob: str, fold: bool):
    body = "".join(".*" if c == "*" else "." if c == "?" else re.escape(c) for c in glob)
    return re.compile(body, re.DOTALL | (re.IGNORECASE if fold else 0))


def like(glob, text: str, fold: bool = False) -> bool:
    glob = re.sub(r"\*+", "*", str(glob))
    if glob.count("*") > 8:
        return True
    return _pattern(glob, fold).fullmatch(text) is not None


def _covers(statement: dict, key: str, text: str, fold: bool) -> bool:
    allow = statement.get("Effect") == "Allow"
    if key in statement:
        return any(like(_widened(g) if allow else g, text, fold) for g in many(statement[key]))
    if "Not" + key in statement:
        return not any(like(g if allow else _widened(g), text, fold) for g in many(statement["Not" + key]))
    return False


def _widened(glob) -> str:
    """Exports name regions and the six random characters of a secret's ARN, the estate file does not: any will do."""
    parts = str(glob).split(":", 5)
    if len(parts) == 6 and parts[0] == "arn" and parts[3]:
        parts[3] = "*"
        if parts[2] == "secretsmanager":
            parts[5] = re.sub(r"-\w{6}$", "-*", parts[5])
    return ":".join(parts)


def allows(statements: list[dict], action: str, resource: str) -> bool:
    """Deny wins. A condition on an Allow counts as met; a condition on a Deny counts as not met."""
    hit = [s for s in statements if _covers(s, "Action", action, True) and _covers(s, "Resource", resource, False)]
    if any(s.get("Effect") == "Deny" and not s.get("Condition") for s in hit):
        return False
    return any(s.get("Effect") == "Allow" for s in hit)


def _object(value) -> dict:
    return value if isinstance(value, dict) else {}


def aws_principals(statement: dict) -> list[str]:
    p = statement.get("Principal")
    if p == "*":
        return ["*"]
    return [str(x) for x in many(p.get("AWS"))] if isinstance(p, dict) else []


def account_of(principal: str) -> str | None:
    if re.fullmatch(r"\d{12}", principal):
        return principal
    m = re.match(r"arn:aws[\w-]*:(?:iam|sts)::(\d{12}):", principal)
    return m[1] if m else None


def is_account(principal: str) -> bool:
    return principal == "*" or principal.endswith(":root") or bool(re.fullmatch(r"\d{12}", principal))


def trust_allows(trust: dict) -> list[dict]:
    return [s for s in many(trust.get("Statement")) if isinstance(s, dict) and s.get("Effect") == "Allow"]


def trusts_repository(trust: dict, repo: str) -> bool:
    """Can a workflow of this repository take the role? A rule on the branch or the environment does not count as
    protection: who can write to the repository may be able to run there too."""
    for s in trust_allows(trust):
        p = s.get("Principal")
        federated = many(p.get("Federated")) if isinstance(p, dict) else []
        if not any("token.actions.githubusercontent.com" in str(f) for f in federated):
            continue
        subjects = [g for test, keys in _object(s.get("Condition")).items() if test.startswith("String")
                    and "Not" not in test and isinstance(keys, dict)
                    for k, v in keys.items() if k.lower().endswith(":sub") for g in many(v)]
        if not subjects or any(like(":".join(str(g).split(":")[:2]), f"repo:{repo}") for g in subjects):
            return True
    return False
