"""What kubectl apply and Argo CD do to an object: three-way merge, and the drift test built on it.

Kubernetes merges some lists by a key and replaces the others whole. That difference decides whether
a change made by hand is undone, or stays without anybody seeing it.
"""

import copy
import json
import re

MERGE_KEYS = {
    "containers": "name", "initContainers": "name", "ephemeralContainers": "name", "env": "name",
    "volumes": "name", "volumeMounts": "mountPath", "volumeDevices": "devicePath", "imagePullSecrets": "name",
    "hostAliases": "ip", "topologySpreadConstraints": "topologyKey", "conditions": "type", "secrets": "name",
    "ownerReferences": "uid", "schedulingGates": "name", "resourceClaims": "name",
}
BUILTIN_GROUPS = {"", "apps", "batch", "autoscaling", "policy", "extensions"}
LAST_APPLIED = "kubectl.kubernetes.io/last-applied-configuration"
SERVER_METADATA = ("managedFields", "resourceVersion", "uid", "creationTimestamp", "generation", "selfLink")
_QUANTITY = re.compile(r"^([0-9]*\.?[0-9]+)(m|k|M|G|T|P|Ki|Mi|Gi|Ti|Pi)?$")
_SCALE = {"m": 1e-3, None: 1, "k": 1e3, "M": 1e6, "G": 1e9, "T": 1e12, "P": 1e15,
          "Ki": 2**10, "Mi": 2**20, "Gi": 2**30, "Ti": 2**40, "Pi": 2**50}


def group(obj):
    api = obj.get("apiVersion", "")
    return api.split("/")[0] if "/" in api else ""


def ref(obj):
    return group(obj), obj.get("kind", ""), obj.get("metadata", {}).get("name", "")


def uses_strategic_merge(obj):
    g = group(obj)
    return g in BUILTIN_GROUPS or g.endswith(".k8s.io") and g != "gateway.networking.k8s.io"


def merge_key(field, items, strategic):
    """The key a list is merged by, or None when it is replaced whole."""
    if not strategic or not items or not all(isinstance(i, dict) for i in items):
        return None
    key = "containerPort" if field == "ports" and any("containerPort" in i for i in items) else MERGE_KEYS.get(field)
    if field == "ports" and key is None and any("port" in i for i in items):
        key = "port"
    return key if key and all(key in i for i in items) else None


def quantity(value):
    m = _QUANTITY.match(str(value))
    return float(m[1]) * _SCALE[m[2]] if m else None


def same(a, b, path=()):
    """Equal the way the API server sees it: 2048Mi is 2Gi inside resources, and nowhere else."""
    if a == b and type(a) is type(b):
        return True
    if any(p in ("limits", "requests") for p in path) and a is not None and b is not None:
        qa, qb = quantity(a), quantity(b)
        return qa is not None and qa == qb
    return False


def prune_nulls(node):
    if isinstance(node, dict):
        return {k: prune_nulls(v) for k, v in node.items() if v is not None}
    if isinstance(node, list):
        return [prune_nulls(v) for v in node]
    return node


def clean(obj):
    """An object without what only the server writes."""
    out = prune_nulls(copy.deepcopy(obj))
    out.pop("status", None)
    meta = out.get("metadata", {})
    for k in SERVER_METADATA:
        meta.pop(k, None)
    notes = meta.get("annotations")
    if isinstance(notes, dict):
        notes.pop(LAST_APPLIED, None)
        notes.pop("deployment.kubernetes.io/revision", None)
        if not notes:
            meta.pop("annotations")
    return out


def last_applied(live):
    raw = (live.get("metadata", {}).get("annotations") or {}).get(LAST_APPLIED)
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    return clean(parsed) if isinstance(parsed, dict) else None


def three_way(original, target, live, strategic, path=()):
    """Apply `target` over `live`: set what target names, drop what only `original` named, keep the rest."""
    out = dict(live)
    for k in original:
        if k not in target:
            out.pop(k, None)
    for k, want in target.items():
        out[k] = _merge_value(original.get(k), want, live.get(k), strategic, (*path, k))
    if strategic and path and _retains(path):
        out = {k: v for k, v in out.items() if k in target or _is_default_rollout(target, k, v)}
    return out


def _is_default_rollout(target, key, value):
    return key == "rollingUpdate" and target.get("type", "RollingUpdate") == "RollingUpdate" \
        and value == {"maxSurge": "25%", "maxUnavailable": "25%"}


def _retains(path):
    """Maps Kubernetes patches with retainKeys: what the target does not name goes away."""
    return path[-1] == "strategy" and path[0] == "spec" or len(path) > 1 and path[-2] == "volumes"


def _merge_value(orig, want, have, strategic, path):
    if isinstance(want, dict) and isinstance(have, dict):
        return three_way(orig if isinstance(orig, dict) else {}, want, have, strategic, path)
    if isinstance(want, list) and isinstance(have, list):
        key = merge_key(path[-1], want + have, strategic)
        if key:
            return _merge_list(orig if isinstance(orig, list) else [], want, have, key, path)
    if same(want, have, path):
        return have
    return copy.deepcopy(want)


def _merge_list(orig, want, have, key, path):
    orig_by = {i[key]: i for i in orig if isinstance(i, dict) and key in i}
    want_by = {i[key]: i for i in want}
    have_by = {i[key]: i for i in have}
    kept = [i for i in have if i[key] not in want_by and i[key] not in orig_by]
    merged = [
        three_way(orig_by.get(k, {}), w, have_by[k], True, (*path, k)) if k in have_by else copy.deepcopy(w)
        for k, w in want_by.items()
    ]
    # Keep the live order when nothing moved, so that an entry added by hand does not read as drift.
    result = {i[key]: i for i in merged + kept}
    live_order = [k for k in have_by if k in result]
    if [k for k in live_order if k in want_by] == [k for k in want_by if k in have_by]:
        added = [k for k in want_by if k not in have_by]
        return [result[k] for k in live_order + added]
    return merged + kept


def flatten(obj, strategic=None, path=()):
    """Leaves of an object as {path: value}; items of keyed lists are addressed by (key, value)."""
    if strategic is None:
        strategic = uses_strategic_merge(obj)
    if isinstance(obj, dict) and obj:
        out = {}
        for k, v in obj.items():
            out.update(flatten(v, strategic, (*path, k)))
        return out
    if isinstance(obj, list) and path:
        key = merge_key(path[-1], obj, strategic)
        if key:
            out = {}
            for item in obj:
                out.update(flatten(item, strategic, (*path, (key, item[key]))))
            return out
    return {path: obj}


def changed(before, after):
    """Leaf paths that differ, as {path: (before, after)}; an absent leaf is None."""
    a, b = flatten(before), flatten(after)
    diff = {}
    for p in [*a, *(p for p in b if p not in a)]:
        x, y = a.get(p), b.get(p)
        if not same(x, y, p) and not (x in ({}, []) and y is None or y in ({}, []) and x is None):
            diff[p] = (x, y)
    return diff


def show_path(path):
    out = ""
    for p in path:
        if isinstance(p, tuple):
            out += f"[{p[1]}]"
        else:
            out += ("." if out else "") + (p if re.fullmatch(r"[\w-]+", str(p)) else f'"{p}"')
    return out


class IgnoreRules:
    """spec.ignoreDifferences of an Application, for JSON pointers and plain dotted jq paths."""

    def __init__(self, app_spec):
        self.rules, self.not_read = [], []
        for r in app_spec.get("ignoreDifferences") or []:
            paths = []
            for p in r.get("jsonPointers") or []:
                paths.append([s.replace("~1", "/").replace("~0", "~") for s in str(p).strip("/").split("/")])
            for p in r.get("jqPathExpressions") or []:
                if re.fullmatch(r"(\.[A-Za-z_][\w-]*)+", str(p)):
                    paths.append(str(p).strip(".").split("."))
                else:
                    self.not_read.append(str(p))
            self.not_read += [f"managedFieldsManagers: {m}" for m in r.get("managedFieldsManagers") or []]
            self.rules.append((r, paths))

    def paths(self, obj):
        g, kind, name = ref(obj)
        ns = obj.get("metadata", {}).get("namespace")
        out = []
        for r, paths in self.rules:
            if r.get("group", "") in (g, "*") and r.get("kind") in (kind, "*") and r.get("name", name) == name \
                    and (not r.get("namespace") or r["namespace"] == ns):
                out += paths
        return out

    def strip(self, obj):
        paths = self.paths(obj)
        if not paths:
            return obj
        obj = copy.deepcopy(obj)
        for p in paths:
            node = _walk(obj, p[:-1])
            if isinstance(node, dict):
                node.pop(p[-1], None)
            elif isinstance(node, list) and p[-1].isdigit() and int(p[-1]) < len(node):
                node.pop(int(p[-1]))
        return obj

    def keep_live(self, target, live):
        """RespectIgnoreDifferences=true: the ignored fields of the target take the live value."""
        target = copy.deepcopy(target)
        for p in self.paths(target):
            have = _walk(live, p)
            node = target
            for step in p[:-1]:
                if isinstance(node, dict):
                    node = node.setdefault(step, {}) if have is not None else node.get(step, {})
                else:
                    node = _walk(node, [step])
            if isinstance(node, dict):
                if have is None:
                    node.pop(p[-1], None)
                else:
                    node[p[-1]] = copy.deepcopy(have)
            elif isinstance(node, list) and p[-1].isdigit() and int(p[-1]) < len(node) and have is not None:
                node[int(p[-1])] = copy.deepcopy(have)
        return target


def _walk(node, path):
    for step in path:
        if isinstance(node, dict):
            node = node.get(step)
        elif isinstance(node, list) and step.isdigit() and int(step) < len(node):
            node = node[int(step)]
        else:
            return None
    return node


def apply(original, target, live):
    """The live object after a sync of `target`."""
    return three_way(original or target, target, live, uses_strategic_merge(target))


def out_of_sync(original, target, live, ignore=None):
    """Argo CD's test: would applying Git change the live object?"""
    if ignore:
        original, target, live = (ignore.strip(o) if o else o for o in (original, target, live))
    return apply(original, target, live) != live
