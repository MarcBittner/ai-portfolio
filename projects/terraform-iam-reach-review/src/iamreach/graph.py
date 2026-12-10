"""Plan JSON plus a read of the live account, joined into service -> role -> policies, before and after the change."""

from __future__ import annotations

from dataclasses import dataclass, field

from iamreach import iam

SERVICE_TYPES = {"aws_lambda_function": ("function_name", "role"), "aws_ecs_task_definition": ("family", "task_role_arn")}
DATA_TYPES = {"aws_s3_bucket": "bucket", "aws_secretsmanager_secret": "name", "aws_dynamodb_table": "name"}
IAM_TYPES = ("aws_iam_policy", "aws_iam_role_policy", "aws_iam_role_policy_attachment")


@dataclass
class Service:
    address: str
    name: str
    role: str
    public: bool


@dataclass
class Asset:
    address: str
    name: str
    kind: str
    arn: str
    data_class: str


@dataclass
class Side:
    services: dict[str, Service] = field(default_factory=dict)
    assets: dict[str, Asset] = field(default_factory=dict)
    grants: dict[str, list[iam.Statement]] = field(default_factory=dict)


@dataclass
class Graph:
    before: Side
    after: Side
    changed: list[dict]
    gaps: list[dict]


def _asset_arn(kind: str, name: str, values: dict) -> str:
    if values.get("arn"):
        return values["arn"]
    if kind == "aws_s3_bucket":
        return f"arn:aws:s3:::{name}"
    if kind == "aws_secretsmanager_secret":
        return f"arn:aws:secretsmanager:us-east-1:111122223333:secret:{name}"
    return f"arn:aws:dynamodb:us-east-1:111122223333:table/{name}"


def _side(rows: list[dict], key: str, live: dict, gaps: list[dict]) -> Side:
    side = Side()
    policies: dict[str, tuple[str, object]] = {}
    for r in rows:
        v = r["change"].get(key)
        if v and r["type"] == "aws_iam_policy":
            policies[v.get("arn") or v.get("name", "")] = (r["address"], v.get("policy"))

    def grant(role: str, document, source: str) -> None:
        try:
            side.grants.setdefault(role, []).extend(iam.statements(document, source))
        except (ValueError, TypeError) as exc:
            if key == "after":
                gaps.append({"role": role, "source": source, "why": f"policy could not be read ({str(exc)[:80]})"})

    for r in rows:
        v, t = r["change"].get(key), r["type"]
        if key == "after" and t in IAM_TYPES and (r["change"].get("after_unknown") or {}).get("policy"):
            role = (v or {}).get("role") or "?"
            gaps.append({"role": role, "source": r["address"], "why": "policy is only known after apply"})
            continue
        if not v:
            continue
        if t in SERVICE_TYPES:
            name_key, role_key = SERVICE_TYPES[t]
            role = str(v.get(role_key) or "").rsplit("/", 1)[-1]
            name = v.get(name_key) or r["address"]
            side.services[name] = Service(r["address"], name, role, (v.get("tags") or {}).get("exposure") == "public")
        elif t in DATA_TYPES:
            name = v.get(DATA_TYPES[t]) or r["address"]
            side.assets[name] = Asset(r["address"], name, t, _asset_arn(t, name, v), (v.get("tags") or {}).get("data_class", ""))
        elif t == "aws_iam_role_policy":
            grant(v.get("role", "?"), v.get("policy"), r["address"])
        elif t == "aws_iam_role_policy_attachment":
            arn = v.get("policy_arn", "")
            if arn in policies:
                grant(v.get("role", "?"), policies[arn][1], f"{policies[arn][0]} via {r['address']}")
            elif arn in live.get("policies", {}):
                grant(v.get("role", "?"), live["policies"][arn], f"live policy {arn.rsplit('/', 1)[-1]} via {r['address']}")
            elif key == "after":
                gaps.append({"role": v.get("role", "?"), "source": r["address"], "why": f"attached policy {arn} is not in the plan and was not read from the account"})

    # Policies attached outside Terraform exist before and after: the plan alone never shows them.
    for role, info in live.get("roles", {}).items():
        if info.get("error"):
            if key == "after":
                gaps.append({"role": role, "source": info.get("call", "iam:ListAttachedRolePolicies"), "why": info["error"]})
            continue
        for p in info.get("attached", []):
            grant(role, p["document"], f"live account: {p['name']} (attached outside Terraform)")
        if info.get("truncated") and key == "after":
            gaps.append({"role": role, "source": info.get("call", "iam:ListAttachedRolePolicies"), "why": "response was truncated and the next page was not read"})
    return side


def build(plan: dict, live: dict | None = None) -> Graph:
    live = live or {}
    rows = plan.get("resource_changes")
    if not isinstance(rows, list) or not rows:
        raise ValueError("expected the output of `terraform show -json plan.out`, with a resource_changes list")
    if not all(isinstance(r, dict) and {"address", "type", "change"} <= r.keys() and isinstance(r["change"], dict) for r in rows):
        raise ValueError("every resource change needs address, type and change")
    gaps: list[dict] = []
    before = _side(rows, "before", live, gaps)
    after = _side(rows, "after", live, gaps)
    changed = [{"address": r["address"], "type": r["type"], "actions": r["change"].get("actions", []),
                "before": r["change"].get("before"), "after": r["change"].get("after")}
               for r in rows if r["change"].get("actions", ["no-op"]) not in (["no-op"], ["read"])]
    return Graph(before, after, changed, gaps)
