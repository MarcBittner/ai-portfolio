"""One-line changes to the files, each tried on a copy.

A change is offered only if every way from the chosen container is then shut and
everything the shop needs still works.
"""

import json
from dataclasses import dataclass, field

from . import engine
from .files import load

# Narrowing a grant comes before removing one.
ORDER = ["limit-names", "trust-only", "drop-verb", "drop-note", "narrow-network", "unbind",
         "no-token", "drop-env"]


@dataclass
class Change:
    key: str
    title: str
    file: str
    line: int
    op: str  # replace, insert (before this line) or delete
    new: str = ""
    removed: str = ""
    added: str = ""
    closes: bool = False
    breaks: list = field(default_factory=list)


@dataclass
class Found:
    chosen: Change | None
    tried: list


def apply(texts: dict, change: Change) -> dict:
    lines = texts[change.file].splitlines()
    at = change.line - 1
    if change.op == "delete":
        del lines[at]
    elif change.op == "insert":
        lines.insert(at, change.new)
    else:
        lines[at] = change.new
    return {**texts, change.file: "\n".join(lines) + "\n"}


def _make(shop, key, title, file, line, op, new=""):
    old = shop.quote(file, line) if op != "insert" else ""
    return Change(key, title, file, line, op, new, removed=old.strip(), added=new.strip())


def _verb_changes(shop, role, account, verbs_to_drop):
    for rule in shop.roles[role]["rules"]:
        if not any(v in rule["verbs"] for v in verbs_to_drop):
            continue
        line = rule.lines["verbs"]
        text = shop.quote("roles.yaml", line)
        for verb in verbs_to_drop:
            left = [v for v in rule["verbs"] if v != verb]
            if verb in rule["verbs"] and left:
                new = text[:text.index("[")] + json.dumps(left)
                yield _make(shop, f"drop-verb:{role}:{verb}", f"Take “{verb}” out of the role “{role}”",
                            "roles.yaml", line, "replace", new)
    for subject, bound, line in shop.bindings:
        if subject == account and bound == role:
            yield _make(shop, f"unbind:{role}:{account}", f"Take the role “{role}” away from “{account}”",
                        "roles.yaml", line, "delete")


def _from_grant(shop, grant):
    kind = grant[0]
    if kind == "read":
        _, role, account = grant
        rule = next(r for r in shop.roles[role]["rules"] if "secrets" in r["resources"])
        needed = [n["check"]["name"] for n in shop.needs
                  if n["check"].get("resource") == "secrets" and n["check"].get("name")
                  and shop.workloads[n["check"]["workload"]].account == account]
        if needed and "resourceNames" not in rule:
            line = rule.lines["verbs"]
            pad = " " * (len(shop.quote("roles.yaml", line)) - len(shop.quote("roles.yaml", line).lstrip()))
            yield _make(shop, f"limit-names:{role}", "Name the one secret this account needs",
                        "roles.yaml", line, "insert", f"{pad}resourceNames: {json.dumps(needed)}")
        yield from _verb_changes(shop, role, account, [v for v in ("list", "get") if v in rule["verbs"]])
    elif kind == "create":
        yield from _verb_changes(shop, grant[1], grant[2], ["create"])
    elif kind == "trust":
        condition = shop.aws["AssumeRolePolicyDocument"]["Statement"][0]["Condition"]
        for pairs in condition.values():
            for claim, value in pairs.items():
                if not claim.endswith(":sub"):
                    continue
                line = pairs.lines[claim]
                for need in shop.needs:
                    if need["check"]["kind"] != "cloud":
                        continue
                    account = shop.workloads[need["check"]["workload"]].account
                    wanted = f"system:serviceaccount:{engine.NAMESPACE}:{account}"
                    if value != wanted:
                        yield _make(shop, f"trust-only:{account}",
                                    f"Let the AWS role trust only the account “{account}”", "aws-role.json",
                                    line, "replace", shop.quote("aws-role.json", line).replace(value, wanted))
    elif kind == "note":
        account = grant[1]
        notes = shop.accounts[account]["metadata"]["annotations"]
        line = notes.lines[engine.ROLE_NOTE]
        yield _make(shop, f"drop-note:{account}", f"Remove the AWS role mark from “{account}”",
                    "accounts.yaml", line, "delete")
    elif kind == "mounted":
        account = grant[1]
        doc = shop.accounts[account]
        if "automountServiceAccountToken" not in doc:
            yield _make(shop, f"no-token:{account}", f"Stop handing “{account}” its token",
                        "accounts.yaml", doc.end + 1, "insert", "automountServiceAccountToken: false")
    elif kind == "env":
        for secret, line in shop.workloads[grant[1]].secrets.items():
            yield _make(shop, f"drop-env:{grant[1]}", f"Take “{secret}” away from “{grant[1]}”",
                        "workloads.yaml", line, "delete")
    elif kind == "net":
        for policy in shop.policies:
            for rule in policy["ingress"]:
                for selector, line in rule["peers"]:
                    text = shop.quote("network.yaml", line)
                    old = ", ".join(f"{k}: {v}" for k, v in selector.items())
                    if "{matchLabels:" in text:
                        yield _make(shop, f"narrow-network:{policy['name']}",
                                    "Let only the orders service into the database", "network.yaml", line,
                                    "replace", text.replace("{" + old + "}", "{app: orders-api}"))


def recommend(texts: dict, start: str) -> Found:
    shop = load(texts)
    changes = {}
    for way in engine.analyse(shop, start).ways:
        for step in way.steps:
            for grant in step.grants:
                for change in _from_grant(shop, grant):
                    changes.setdefault(change.key, change)
    tried = sorted(changes.values(), key=lambda c: ORDER.index(c.key.split(":")[0]))
    for change in tried:
        after = load(apply(texts, change))
        change.closes = not engine.analyse(after, start).ways
        change.breaks = [n["text"] for n in after.needs if not engine.check_need(after, n)]
    return Found(next((c for c in tried if c.closes and not c.breaks), None), tried)
