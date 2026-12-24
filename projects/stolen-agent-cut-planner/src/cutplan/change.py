"""Write chosen changes into the real files, then ask those files what the log would still be allowed to do."""
import copy
import re
from collections import defaultdict

import yaml

from .graph import allowed, covers, grants, trusts_directly, uses
from .load import IRSA, POD_AT, Use, World, assemble, many, namespace, pod_spec, statements

PERSON = "person:"


def broad(resource: str) -> str:
    """Objects in a bucket come and go, so a used object stands for its bucket. Other resources stay exact."""
    m = re.match(r"(arn:aws:s3:::[^/]+)/", resource)
    return f"{m[1]}/*" if m else resource


def own_identities(world: World, workload: str) -> set[str]:
    """What a workload runs as directly: its account and the cloud role written on it."""
    w = world.workloads.get(workload)
    if not w:
        return set()
    out = {f"sa/{w.account}"}
    for d in world.cluster:
        if d["kind"] == "ServiceAccount" and f"{namespace(d)}/{d['metadata']['name']}" == w.account:
            arn = d["metadata"].get("annotations", {}).get(IRSA)
            out |= {f"role/{n}" for n, r in world.iam.items() if r["Arn"] == arn}
    return out


def leaves(use: Use, how: frozenset) -> bool:
    """how: "approve" moves the people off a permission, "split <job>" moves that job. Everything unused goes in any case."""
    return ("approve" in how and use.workload.startswith(PERSON)) or f"split {use.workload}" in how


def _exact(rows: list[Use], sid: str) -> list[dict]:
    """One statement per set of resources, so that no action gains a resource it was not used on."""
    seen = defaultdict(set)
    for u in rows:
        seen[u.action].add(broad(u.resource))
    by = defaultdict(list)
    for action, resources in sorted(seen.items()):
        by[tuple(sorted(resources))].append(action)
    clean = re.sub(r"[^A-Za-z0-9]", "", sid) or "Used"
    return [{"Sid": clean if i == 0 else f"{clean}{i + 1}", "Effect": "Allow", "Action": a, "Resource": list(r)}
            for i, (r, a) in enumerate(by.items())]


def _free(name: str, taken) -> str:
    out, n = name[:60], 2
    while out in taken:
        out, n = f"{name[:57]}-{n}", n + 1
    return out


def _role(world, name, like_role, trust, rows) -> dict:
    prefix = like_role["Arn"].rsplit("/", 1)[0]
    return {"RoleName": name, "Arn": f"{prefix}/{name}", "Tags": copy.deepcopy(many(like_role.get("Tags"))),
            "AssumeRolePolicyDocument": {"Version": "2012-10-17", "Statement": trust},
            "RolePolicyList": [{"PolicyName": name, "PolicyDocument": {
                "Version": "2012-10-17", "Statement": _exact(rows, "Used")}}]}


def _rules(rows: list[Use]) -> list[dict]:
    group = {"deployments": "apps", "statefulsets": "apps", "daemonsets": "apps", "replicasets": "apps", "jobs": "batch",
             "cronjobs": "batch", "roles": "rbac.authorization.k8s.io", "clusterroles": "rbac.authorization.k8s.io"}
    pairs = sorted({tuple(u.action.split(" ", 1)) for u in rows if " " in u.action})
    return [{"apiGroups": [group.get(kind.split("/")[0], "")], "resources": [kind], "verbs": [verb]} for verb, kind in pairs]


def _split(world: World, new_iam, new_cluster, workload: str, rows: list[Use], moved) -> None:
    ns0, _, base = workload.partition("/")
    spaces = {namespace(d) for d in world.cluster} | {a.split("/")[0] for a in world.accounts}
    ns = _free(base, spaces)
    mine = own_identities(world, workload)
    notes, swap = {}, {}
    for identity in sorted(i for i in mine if i.startswith("role/")):
        used = [u for u in rows if u.workload == workload and u.identity == identity]
        old = world.iam[identity[5:]]
        trust = next((copy.deepcopy(st) for st in old["AssumeRolePolicyDocument"]["Statement"]
                      if "Federated" in (st["Principal"] if isinstance(st["Principal"], dict) else {})), None)
        if not used or not trust:
            continue
        key = next((k for b in trust.get("Condition", {}).values() if isinstance(b, dict) for k in b if k.endswith(":sub")),
                   "oidc:sub")
        trust["Condition"] = {"StringEquals": {key: f"system:serviceaccount:{ns}:{base}"}}
        name = _free(base, new_iam)
        new_iam[name] = _role(world, name, old, [trust], used)
        notes, swap[identity] = {IRSA: new_iam[name]["Arn"]}, f"role/{name}"
        for u in used:
            _follow(new_iam, u, old["Arn"], new_iam[name]["Arn"])
    account = {"apiVersion": "v1", "kind": "ServiceAccount", "metadata": {"name": base, "namespace": ns}}
    if notes:
        account["metadata"]["annotations"] = notes
    new_cluster += [{"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": ns}}, account]
    for identity in (i for i in mine if i.startswith("sa/")):
        swap[identity] = f"sa/{ns}/{base}"
        used = [u for u in rows if u.workload == workload and u.identity == identity]
        for space in sorted({u.resource.split("/")[0] for u in used}):
            api = "rbac.authorization.k8s.io"
            here = [u for u in used if u.resource.split("/")[0] == space]
            new_cluster += [{"apiVersion": f"{api}/v1", "kind": "Role", "metadata": {"name": base, "namespace": space},
                             "rules": _rules(here)},
                            {"apiVersion": f"{api}/v1", "kind": "RoleBinding", "metadata": {"name": base, "namespace": space},
                             "subjects": [{"kind": "ServiceAccount", "name": base, "namespace": ns}],
                             "roleRef": {"apiGroup": api, "kind": "Role", "name": base}}]
    for d in new_cluster:
        if d["kind"] in POD_AT and f"{namespace(d)}/{d['metadata']['name']}" == workload:
            d["metadata"]["namespace"] = ns
            pod_spec(d)["serviceAccountName"] = base
    moved["split"][workload] = swap
    moved["now"][workload] = f"{ns}/{base}"


def _follow(iam, use: Use, old_arn: str, new_arn: str) -> None:
    """Where the target of an sts:AssumeRole names the old role, it must name the new one too."""
    target = next((r for r in iam.values() if r["Arn"] == use.resource), None)
    if use.action != "sts:AssumeRole" or not target:
        return
    for st in target["AssumeRolePolicyDocument"]["Statement"]:
        if isinstance(st["Principal"], dict) and old_arn in many(st["Principal"].get("AWS")):
            names = many(st["Principal"]["AWS"])
            st["Principal"]["AWS"] = names if new_arn in names else [*names, new_arn]


def apply_ops(world: World, ops: dict[tuple, frozenset], rows: list[Use]) -> tuple[World, dict]:
    """New files, and where each split job or approved person now gets its access."""
    iam, cluster = copy.deepcopy(world.iam), copy.deepcopy(world.cluster)
    known, moved = grants(world), {"split": {}, "now": {}, "approve": {}}
    edits, asked, jobs_all = {}, defaultdict(list), set()
    for gid, how in ops.items():
        g = known[gid]
        mine = [u for u in rows if u.identity in g.holders and uses(world, g, u.action, u.resource)]
        edits[gid] = [u for u in mine if not leaves(u, how)]
        if "approve" in how:
            for u in mine:
                if u.workload.startswith(PERSON):
                    asked[u.identity].append(u)
        jobs_all |= {m[6:] for m in how if m.startswith("split ")}
    for gid, kept in sorted(edits.items(), key=lambda kv: tuple(map(str, kv[0])), reverse=True):
        if gid[0] == "iam":
            _, role, p, s = gid
            block = iam[role]["RolePolicyList"][p]["PolicyDocument"]["Statement"]
            block[s] = _exact(kept, block[s].get("Sid") or "Used")
        elif gid[0] == "rbac":
            _, kind, ns, name, i = gid
            doc = next(d for d in cluster if d["kind"] == kind and d["metadata"]["name"] == name
                       and (kind == "ClusterRole" or namespace(d) == ns))
            doc["rules"][i] = _rules(kept)
    for role in iam.values():
        for policy in role["RolePolicyList"]:
            flat = [x for st in policy["PolicyDocument"]["Statement"] for x in (st if isinstance(st, list) else [st])]
            policy["PolicyDocument"]["Statement"] = flat
    for d in cluster:
        if d["kind"] in ("Role", "ClusterRole"):
            d["rules"] = [x for r in d["rules"] for x in (r if isinstance(r, list) else [r])]
    for identity, people in sorted(asked.items()):
        if identity.startswith("role/"):
            old = world.iam[identity[5:]]
            name = _free(f"{identity[5:]}-on-request", iam)
            prefix = old["Arn"].rsplit("/", 1)[0]
            trust = {"Effect": "Allow", "Principal": {"AWS": [f"{prefix}/access-approvals"]}, "Action": "sts:AssumeRole"}
            iam[name] = _role(world, name, old, [trust], people)
            for u in people:
                _follow(iam, u, old["Arn"], iam[name]["Arn"])
            moved["approve"][identity] = f"role/{name}"
        else:
            moved["approve"][identity] = "an approved, time-limited binding"
    for job in sorted(jobs_all):
        _split(world, iam, cluster, job, rows, moved)
    _close_trust(world, iam, edits, known)
    return assemble(iam, cluster, world.log, world.jewels, world.credentials, world.warnings), moved


def _close_trust(world, iam, edits, known) -> None:
    """Take a role out of a trust once the permission behind it is gone. The trust alone would still let it in."""
    for gid, kept in edits.items():
        if gid[0] == "rbac":
            continue
        a = gid[1] if gid[0] == "iam" else gid[2]
        arn = world.iam[a]["Arn"]
        for b, target in iam.items():
            if gid[0] == "trust" and b != gid[1]:
                continue
            was = gid[0] == "trust" or uses(world, known[gid], "sts:AssumeRole", target["Arn"])
            still = any(u.resource == target["Arn"] for u in kept) or any(
                covers(st, "sts:AssumeRole", target["Arn"]) for *_, st in statements(iam[a]))
            if was and not still and trusts_directly(target, arn):
                out = []
                for st in target["AssumeRolePolicyDocument"]["Statement"]:
                    p = st["Principal"]
                    if isinstance(p, dict) and arn in many(p.get("AWS")):
                        p["AWS"] = [x for x in many(p["AWS"]) if x != arn]
                        if not p["AWS"]:
                            del p["AWS"]
                    if p:
                        out.append(st)
                target["AssumeRolePolicyDocument"]["Statement"] = out


def replay(world: World, log: list[Use], moved: dict) -> list[dict]:
    """Every use in the log against the changed files: still allowed, on approval, or stopped."""
    groups: dict[tuple, list[Use]] = defaultdict(list)
    for u in log:
        groups[u.workload, u.identity, u.action, broad(u.resource)].append(u)
    out = []
    for (workload, identity, action, shown), uses_ in sorted(groups.items()):
        now = moved["split"].get(workload, {}).get(identity, identity)
        ok = all(allowed(world, now, action, r) for r in {u.resource for u in uses_})
        effect = "works" if ok else "stops"
        if not ok and workload.startswith(PERSON) and identity in moved["approve"]:
            to = moved["approve"][identity]
            if identity.startswith("sa/") or all(allowed(world, to, action, r) for r in {u.resource for u in uses_}):
                effect, now = "approval", to
        out.append({"workload": workload, "identity": identity, "now": now, "action": action, "resource": shown, "effect": effect,
                    "uses": sum(u.count for u in uses_), "days": len({u.day for u in uses_}),
                    "last": max(u.day for u in uses_)})
    return out


def diff_texts(world: World, new: World) -> list[tuple[str, str, str]]:
    """(name, before, after) of each file part that differs."""
    import json

    out = []
    for name in sorted(world.iam.keys() | new.iam.keys()):
        a, b = (json.dumps(w.iam[name], indent=1) if name in w.iam else "" for w in (world, new))
        if a != b:
            out.append((f"IAM role {name}", a, b))
    def parts(w):
        got = defaultdict(str)
        for d in w.cluster:
            got[f"{d['kind']} {d['metadata']['name']}"] += yaml.safe_dump(d, sort_keys=False)
        return got
    a, b = parts(world), parts(new)
    out += [(k, a.get(k, ""), b.get(k, "")) for k in sorted(a.keys() | b.keys()) if a.get(k, "") != b.get(k, "")]
    return out
