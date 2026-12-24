"""Which identity can become which, from the files alone. Reach is over-estimated where a condition is unclear."""
import re
from collections import deque
from dataclasses import dataclass
from functools import lru_cache

from .load import OWNER, World, many, namespace, statements

# Creating one of these with iam:PassRole runs code as the passed role.
RUNS_AS = {"lambda:CreateFunction": "lambda.amazonaws.com", "ecs:RunTask": "ecs-tasks.amazonaws.com",
           "ec2:RunInstances": "ec2.amazonaws.com", "codebuild:CreateProject": "codebuild.amazonaws.com",
           "glue:CreateJob": "glue.amazonaws.com", "sagemaker:CreateTrainingJob": "sagemaker.amazonaws.com"}
# These put code into something that already runs as a role, so no iam:PassRole is needed.
TAKES_OVER = {"lambda:UpdateFunctionCode": "lambda.amazonaws.com", "ssm:SendCommand": "ec2.amazonaws.com",
              "ssm:StartSession": "ec2.amazonaws.com"}
REWRITES = ("iam:PutRolePolicy", "iam:AttachRolePolicy", "iam:CreatePolicyVersion", "iam:UpdateAssumeRolePolicy")
MAKES_PODS = tuple(f"{v} {r}" for r in ("pods", "deployments", "statefulsets", "daemonsets", "jobs", "cronjobs", "replicasets",
                                        "replicationcontrollers") for v in ("create", "update", "patch"))
OTHER_TAKEOVER = ("update pods/ephemeralcontainers", "patch pods/ephemeralcontainers", "create pods/exec",
                  "get pods/exec", "create serviceaccounts/token", "impersonate serviceaccounts",
                  "bind roles", "escalate roles", "bind clusterroles", "escalate clusterroles")


@dataclass(frozen=True)
class Grant:
    """One removable permission: an IAM statement, a rule in a cluster role, or a direct trust."""
    id: tuple
    name: str
    owner: str
    holders: tuple[str, ...]
    text: str


@dataclass(frozen=True)
class Edge:
    src: str
    dst: str
    says: str
    # Per grant, the actions and the resource it needs for this step. Removing one grant removes the step.
    needs: tuple[tuple[tuple, tuple[str, ...], str], ...] = ()


@lru_cache(maxsize=20000)
def _pattern(p: str):
    return re.compile("".join(".*" if c == "*" else "." if c == "?" else re.escape(c) for c in p) + r"\Z", re.S)


def like(pattern: str, value: str) -> bool:
    return bool(_pattern(pattern).match(value))


def acts(pattern: str, action: str) -> bool:
    return like(pattern.lower(), action.lower())


def covers(st: dict, action: str, resource: str) -> bool:
    return (st["Effect"] == "Allow" and any(acts(a, action) for a in many(st["Action"]))
            and any(like(r, resource) for r in many(st["Resource"])))


def _principals(st, kind) -> list[str]:
    p = st.get("Principal")
    return ["*"] if p == "*" else [str(x) for x in many(p.get(kind))]


def trusts_directly(role: dict, arn: str) -> bool:
    """Inside one account, a trust that names the role is enough. No permission is needed on the other side."""
    return any(arn in _principals(st, "AWS") for st in role["AssumeRolePolicyDocument"]["Statement"] if st["Effect"] == "Allow")


def trusts_account(role: dict, arn: str) -> bool:
    account = arn.split(":")[4] if arn.count(":") >= 5 else ""
    wide = {"*", account, f"arn:aws:iam::{account}:root"}
    return any(wide & set(_principals(st, "AWS")) for st in role["AssumeRolePolicyDocument"]["Statement"]
               if st["Effect"] == "Allow")


def trusts_account_of_cluster(role: dict, account: str) -> bool:
    ns, name = account.split("/")
    for st in role["AssumeRolePolicyDocument"]["Statement"]:
        if st["Effect"] != "Allow" or not any("oidc-provider/" in p for p in _principals(st, "Federated")):
            continue
        subs = [v for block in st.get("Condition", {}).values() if isinstance(block, dict)
                for k, vs in block.items() if k.endswith(":sub") for v in many(vs)]
        if not subs or any(like(str(s), f"system:serviceaccount:{ns}:{name}") for s in subs):
            return True
    return False


def _serves(role: dict, service: str) -> bool:
    return any(service in _principals(st, "Service") for st in role["AssumeRolePolicyDocument"]["Statement"]
               if st["Effect"] == "Allow")


def _owner(role: dict) -> str:
    return next((str(t.get("Value")) for t in many(role.get("Tags")) if str(t.get("Key", "")).lower() == "owner"), "No owner")


def rbac(world: World):
    """(grant, rule, namespaces it counts in), for each cluster rule that is bound to a service account."""
    all_ns = tuple(sorted({a.split("/")[0] for a in world.accounts}))
    roles = {(d["kind"], namespace(d) if d["kind"] == "Role" else "", d["metadata"]["name"]): d
             for d in world.cluster if d["kind"] in ("Role", "ClusterRole")}
    bound: dict = {}
    for b in world.cluster:
        if b["kind"] not in ("RoleBinding", "ClusterRoleBinding"):
            continue
        ns = namespace(b)
        ref = b["roleRef"]
        key = (ref.get("kind"), ns if ref.get("kind") == "Role" else "", ref.get("name"))
        if key not in roles:
            continue
        holders = set()
        for s in b["subjects"]:
            if s.get("kind") == "ServiceAccount":
                holders.add(f"sa/{s.get('namespace') or ns}/{s.get('name')}")
            elif s.get("kind") == "User" and str(s.get("name")).startswith("system:serviceaccount:"):
                holders.add("sa/" + s["name"].split(":", 2)[2].replace(":", "/"))
            elif s.get("kind") == "Group" and s.get("name") in ("system:serviceaccounts", "system:authenticated"):
                holders |= {f"sa/{a}" for a in world.accounts}
            elif s.get("kind") == "Group" and str(s.get("name")).startswith("system:serviceaccounts:"):
                holders |= {f"sa/{a}" for a in world.accounts if a.startswith(s["name"].split(":")[2] + "/")}
        scope = (ns,) if b["kind"] == "RoleBinding" else all_ns
        got = bound.setdefault(key, (set(), set()))
        got[0].update(holders)
        got[1].update(scope)
    for key, (holders, scope) in bound.items():
        doc = roles[key]
        owner = str(doc["metadata"].get("annotations", {}).get(OWNER, "No owner"))
        for i, rule in enumerate(doc["rules"]):
            text = f"{', '.join(rule.get('verbs', []))} on {', '.join(rule.get('resources', []))} in {', '.join(sorted(scope))}"
            grant = Grant(("rbac", *key, i), f"{key[2]} / rule {i + 1}", owner, tuple(sorted(holders)), text)
            yield grant, rule, tuple(sorted(scope))


def rule_covers(rule: dict, scope, action: str, resource: str) -> bool:
    verb, _, kind = action.partition(" ")
    return (bool({verb, "*"} & set(rule.get("verbs", []))) and bool({kind, "*"} & set(rule.get("resources", [])))
            and resource.split("/")[0] in scope)


def grants(world: World) -> dict[tuple, Grant]:
    out = {}
    for name, role in world.iam.items():
        for p, s, st in statements(role):
            if st["Effect"] == "Allow":
                label = st.get("Sid") or f"statement {s + 1}"
                text = f"{', '.join(many(st['Action']))} on {', '.join(many(st['Resource']))}"
                out["iam", name, p, s] = Grant(("iam", name, p, s), f"{name} / {label}", _owner(role), (f"role/{name}",), text)
    for g, _, _ in rbac(world):
        out[g.id] = g
    for b, role in world.iam.items():
        for a, other in world.iam.items():
            if a != b and trusts_directly(role, other["Arn"]) and not any(
                    covers(st, "sts:AssumeRole", role["Arn"]) for *_, st in statements(other)):
                out["trust", b, a] = Grant(("trust", b, a), f"{b} / trust in {a}", _owner(role), (f"role/{a}",),
                                           f"{b} trusts {a} by name")
    return out


def uses(world: World, g: Grant, action: str, resource: str) -> bool:
    if g.id[0] == "iam":
        _, role, p, s = g.id
        return covers(world.iam[role]["RolePolicyList"][p]["PolicyDocument"]["Statement"][s], action, resource)
    if g.id[0] == "trust":
        return action == "sts:AssumeRole" and resource == world.iam[g.id[1]]["Arn"]
    return any(h.id == g.id and rule_covers(rule, scope, action, resource) for h, rule, scope in rbac(world))


def allowed(world: World, identity: str, action: str, resource: str) -> bool:
    if identity.startswith("sa/"):
        return any(identity in g.holders and rule_covers(rule, scope, action, resource) for g, rule, scope in rbac(world))
    role = world.iam.get(identity[5:])
    if role is None:
        return False
    given = any(covers(st, action, resource) for *_, st in statements(role))
    if action == "sts:AssumeRole":
        target = next((r for r in world.iam.values() if r["Arn"] == resource), None)
        if target:
            return trusts_directly(target, role["Arn"]) or (given and trusts_account(target, role["Arn"]))
    return given


def _role_edges(world: World, name: str, role: dict):
    me, given = f"role:{name}", [(("iam", name, p, s), st) for p, s, st in statements(role) if st["Effect"] == "Allow"]
    for gid, st in given:
        for j, jewel in world.jewels.items():
            hits = tuple(a for a in jewel["actions"] if covers(st, a, jewel["resource"]))
            if hits:
                yield Edge(me, f"jewel:{j}", f"{name} may use {hits[0]} on it", ((gid, hits, jewel["resource"]),))
        for c in world.credentials:
            if covers(st, "secretsmanager:GetSecretValue", c["secret"]):
                opens, secret = c["opens"][5:], c["secret"].rsplit(":", 1)[-1]
                yield Edge(me, f"role:{opens}", f"{name} can read the secret {secret}, which opens {opens}",
                           ((gid, ("secretsmanager:GetSecretValue",), c["secret"]),))
        hits = tuple(a for a in REWRITES if any(acts(p, a) for p in many(st["Action"])))
        if hits:
            for j in world.jewels:
                yield Edge(me, f"jewel:{j}", f"{name} can rewrite permissions with {hits[0]}", ((gid, hits, "*"),))
        for b, target in world.iam.items():
            if b == name:
                continue
            if covers(st, "sts:AssumeRole", target["Arn"]) and (trusts_directly(target, role["Arn"])
                                                               or trusts_account(target, role["Arn"])):
                yield Edge(me, f"role:{b}", f"{name} may become {b}", ((gid, ("sts:AssumeRole",), target["Arn"]),))
            for action, service in TAKES_OVER.items():
                if any(acts(p, action) for p in many(st["Action"])) and _serves(target, service):
                    yield Edge(me, f"role:{b}", f"{name} can put code into what runs as {b} ({action})", ((gid, (action,), "*"),))
            if covers(st, "iam:PassRole", target["Arn"]):
                for action, service in RUNS_AS.items():
                    for other, st2 in given if _serves(target, service) else ():
                        if any(acts(p, action) for p in many(st2["Action"])):
                            yield Edge(me, f"role:{b}", f"{name} can start code that runs as {b} ({action})",
                                       ((gid, ("iam:PassRole",), target["Arn"]), (other, (action,), "*")))


def build(world: World) -> list[Edge]:
    edges = [Edge(f"wl:{w.name}", f"sa:{w.account}", f"{w.name} runs as the account {w.account}")
             for w in world.workloads.values()]
    for name, role in world.iam.items():
        edges += [Edge(f"sa:{a}", f"role:{name}", f"{a} has the cloud role {name}") for a in sorted(world.accounts)
                  if trusts_account_of_cluster(role, a)]
        edges += _role_edges(world, name, role)
    for gid in grants(world):
        if gid[0] == "trust":
            _, b, a = gid
            edges.append(Edge(f"role:{a}", f"role:{b}", f"{b} trusts {a} by name",
                              ((gid, ("sts:AssumeRole",), world.iam[b]["Arn"]),)))
    for g, rule, scope in rbac(world):
        for ns in scope:
            hits = tuple(a for a in MAKES_PODS + OTHER_TAKEOVER if rule_covers(rule, scope, a, ns))
            if hits:
                for h in g.holders:
                    edges += [Edge(f"sa:{h[3:]}", f"sa:{a}", f"{h[3:]} may {hits[0]} in {ns}, and so run as {a}",
                                   ((g.id, hits, ns),))
                              for a in sorted(world.accounts) if a.startswith(ns + "/") and f"sa/{a}" != h]
    return edges


def route(edges: list[Edge], starts: set[str], goals: set[str], gone=lambda e: False) -> list[Edge] | None:
    """Shortest way from a start to a goal over the steps that are left."""
    out: dict[str, list[Edge]] = {}
    for e in edges:
        out.setdefault(e.src, []).append(e)
    came: dict[str, Edge | None] = dict.fromkeys(sorted(starts))
    queue = deque(came)
    while queue:
        at = queue.popleft()
        if at in goals:
            path = []
            while came[at]:
                path.append(came[at])
                at = came[at].src
            return path[::-1]
        for e in out.get(at, ()):
            if e.dst not in came and not gone(e):
                came[e.dst] = e
                queue.append(e.dst)
    return None
