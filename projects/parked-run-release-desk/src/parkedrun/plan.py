"""Reads `terraform show -json` into two worlds: AWS before the apply and AWS after it."""

import json
import re
from dataclasses import dataclass, field

UNREADABLE = "unknown until apply"


class BadInput(ValueError):
    """The visitor's file cannot be used. The message says which part and why."""


@dataclass
class Function:
    arn: str
    latest: str
    versions: dict[str, str] = field(default_factory=dict)
    aliases: dict[str, str] = field(default_factory=dict)
    newest: str = ""
    fresh: bool = False  # created or replaced by this plan, so no older versions exist


@dataclass
class Role:
    statements: list[dict] = field(default_factory=list)
    opaque: str = ""  # why the permissions cannot be read in full


@dataclass
class Machine:
    arn: str
    role: str
    definition: str
    replaced: bool = False


@dataclass
class World:
    functions: dict[str, Function] = field(default_factory=dict)
    roles: dict[str, Role] = field(default_factory=dict)
    machines: dict[str, Machine] = field(default_factory=dict)
    queues: dict[str, str] = field(default_factory=dict)  # url -> arn
    tables: dict[str, str] = field(default_factory=dict)  # name -> arn


def tail(value):
    return str(value or "").rsplit("/", 1)[-1]


def function_name(value):
    """Terraform accepts a name or an ARN wherever a function is named."""
    match = re.search(r":function:([^:]+)", str(value or ""))
    return match.group(1) if match else str(value or "").split(":")[0]


def code_of(side, unknown):
    for key in ("image_uri", "source_code_hash", "s3_object_version", "s3_key", "filename"):
        if unknown.get(key):
            return UNREADABLE
        if side.get(key):
            return tail(side[key]) if key == "image_uri" else f"{side['function_name']}:{side[key]}"
    return f"{side['function_name']}:unnamed"


def statements(text, where):
    try:
        found = json.loads(text)["Statement"]
    except (TypeError, KeyError, ValueError) as error:
        raise BadInput(f"plan: the policy of {where} is not a readable IAM document") from error
    return found if isinstance(found, list) else [found]


def read_plan(plan):
    changes = plan.get("resource_changes") if isinstance(plan, dict) else None
    if not isinstance(changes, list):
        raise BadInput(
            "plan: no resource_changes list. Use the output of: terraform show -json release.tfplan "
            "(the .tfplan file itself is binary)"
        )
    before, after = World(), World()
    rows = []
    for item in changes:
        try:
            if item.get("mode", "managed") != "managed":
                continue
            change = item["change"]
            unknown = change.get("after_unknown") or {}
            rows.append((item["type"], change["actions"], change.get("before"), change.get("after"), unknown))
        except (KeyError, TypeError, AttributeError) as error:
            raise BadInput(f"plan: a resource change has no readable {error}") from error
    try:
        for row in rows:
            _resource(before, after, *row)
        for kind, _, old, new, unknown in rows:
            if kind == "aws_lambda_alias":
                _alias(before, old, {})
                _alias(after, new, unknown)
            if kind == "aws_iam_role_policy_attachment":
                _attachment(before, old, rows, 2)
                _attachment(after, new, rows, 3)
    except (KeyError, TypeError, AttributeError) as error:
        raise BadInput(f"plan: a resource lacks a field it must have ({error})") from error
    if not after.machines and not before.machines:
        raise BadInput("plan: there is no aws_sfn_state_machine in it, so there are no runs to check")
    for world in (before, after):
        for role in world.roles.values():
            if not role.statements and not role.opaque:
                role.opaque = "its permissions are not in this plan"
    return before, after


def _resource(before, after, kind, actions, old, new, unknown):
    replaced = "delete" in actions and "create" in actions
    if kind == "aws_lambda_function":
        name = (old or new)["function_name"]
        if old:
            version = str(old.get("version") or "")
            code = code_of(old, {})
            before.functions[name] = Function(
                old["arn"], code, {version: code} if version.isdigit() else {}, {}, version
            )
        if new:
            name = new["function_name"]
            code = code_of(new, unknown)
            arn = new.get("arn") or (old or {}).get("arn") or f"arn:aws:lambda:*:*:function:{name}"
            fresh = replaced or not old
            versions = {} if fresh else dict(before.functions[name].versions)
            last = "" if fresh else before.functions[name].newest
            newest = last
            if fresh or unknown.get("version"):
                newest = str(int(last) + 1) if last.isdigit() else "1"
                versions[newest] = code
            after.functions[name] = Function(arn, code, versions, {}, newest, fresh)
    elif kind == "aws_iam_role":
        for world, side in ((before, old), (after, new)):
            if side:
                world.roles.setdefault(side["name"], Role())
    elif kind == "aws_iam_role_policy":
        for world, side, hidden in ((before, old, {}), (after, new, unknown)):
            if side:
                role = world.roles.setdefault(tail(side["role"]), Role())
                if hidden.get("policy"):
                    role.opaque = "one of its policies is unknown until apply"
                else:
                    role.statements += statements(side.get("policy"), f"role {tail(side['role'])}")
    elif kind == "aws_sfn_state_machine":
        if old:
            before.machines[old["name"]] = Machine(old["arn"], tail(old["role_arn"]), old["definition"])
        if new:
            text = UNREADABLE if unknown.get("definition") else new.get("definition") or UNREADABLE
            arn = new.get("arn") or (old or {}).get("arn") or f"arn:aws:states:*:*:stateMachine:{new['name']}"
            role = tail(new.get("role_arn")) if new.get("role_arn") else ""
            after.machines[new["name"]] = Machine(arn, role, text, replaced)
    elif kind == "aws_sqs_queue":
        for world, side in ((before, old), (after, new)):
            if side and side.get("url"):
                world.queues[side["url"]] = side.get("arn") or ""
    elif kind == "aws_dynamodb_table":
        for world, side in ((before, old), (after, new)):
            if side:
                world.tables[side["name"]] = side.get("arn") or ""


def _alias(world, side, unknown):
    if not side:
        return
    function = world.functions.get(function_name(side["function_name"]))
    if function is None:
        return
    version = function.newest if unknown.get("function_version") else str(side.get("function_version") or "")
    function.aliases[side["name"]] = "" if side.get("routing_config") else version


def _attachment(world, side, rows, index):
    if not side:
        return
    role = world.roles.setdefault(tail(side["role"]), Role())
    for row in rows:
        policy = row[index]
        if row[0] == "aws_iam_policy" and policy and side.get("policy_arn") and policy.get("arn") == side["policy_arn"]:
            if policy.get("policy"):
                role.statements += statements(policy["policy"], f"policy {policy.get('name')}")
                return
            break
    role.opaque = f"the attached policy {tail(side.get('policy_arn')) or 'without a name'} is not in this plan"


def _listed(value):
    return [str(v) for v in value] if isinstance(value, list) else [str(value)]


def _matches(pattern, value):
    """IAM wildcards. No regular expression: a policy full of stars would make one very slow."""
    if "*" not in pattern and "?" not in pattern:
        return pattern == value
    p = v = 0
    star, mark = -1, 0
    while v < len(value):
        if p < len(pattern) and pattern[p] == "*":
            star, mark = p, v
            p += 1
        elif p < len(pattern) and pattern[p] in ("?", value[v]):
            p, v = p + 1, v + 1
        elif star >= 0:
            mark += 1
            p, v = star + 1, mark
        else:
            return False
    return not pattern[p:].strip("*")


def allows(role, action, resource):
    """True or False as IAM would decide it, None where the plan does not hold enough to know."""
    allowed, unsure = False, bool(role.opaque)
    for item in role.statements:
        if "NotAction" in item or "NotResource" in item:
            unsure = True
            continue
        if not any(_matches(p.lower(), action.lower()) for p in _listed(item.get("Action", []))):
            continue
        if not any(_matches(p, resource) for p in _listed(item.get("Resource", []))):
            continue
        if item.get("Condition"):
            unsure = True
        elif item.get("Effect") == "Deny":
            return False
        else:
            allowed = True
    if unsure and (not allowed or any(s.get("Effect") == "Deny" for s in role.statements)):
        return None
    return allowed
