"""Reads a runbook written as real kubectl, argocd and git commands, and carries the kubectl ones out on objects."""

import copy
import json
import re
import shlex
from dataclasses import dataclass, field

from .errors import InputError
from .merge import MERGE_KEYS, group, quantity, three_way, uses_strategic_merge

KINDS = {
    "Deployment": "deployment deployments deploy", "StatefulSet": "statefulset statefulsets sts",
    "DaemonSet": "daemonset daemonsets ds", "ConfigMap": "configmap configmaps cm",
    "HorizontalPodAutoscaler": "horizontalpodautoscaler horizontalpodautoscalers hpa",
    "Service": "service services svc", "Pod": "pod pods po", "Application": "application applications app apps",
    "PodDisruptionBudget": "poddisruptionbudget poddisruptionbudgets pdb", "CronJob": "cronjob cronjobs cj",
    "Ingress": "ingress ingresses ing", "NetworkPolicy": "networkpolicy networkpolicies netpol",
    "ServiceAccount": "serviceaccount serviceaccounts sa",
}
ALIASES = {a: k for k, names in KINDS.items() for a in names.split()}
SHORT = {"n": "namespace", "c": "container", "p": "patch", "l": "selector"}
SWITCHES = {"self-heal", "auto-prune", "allow-empty", "prune", "refresh", "hard-refresh", "overwrite", "force", "now",
            "wait", "ignore-not-found", "grpc-web", "dry-run"}
# A flag outside these lists would change what the command does, so it is refused and not skipped.
ANYWHERE = {"namespace", "context", "kubeconfig", "cluster", "field-manager", "server", "grpc-web", "app-namespace"}
FLAGS = {
    "set-image": set(), "set-env": {"container", "overwrite"}, "set-resources": {"container", "limits", "requests"},
    "scale": {"replicas"}, "patch": {"type", "patch"}, "rollout": {"to-revision"},
    "delete": {"force", "now", "wait", "grace-period", "ignore-not-found"},
    "annotate": {"overwrite"}, "label": {"overwrite"},
    "app-set": {"sync-policy", "self-heal", "auto-prune", "allow-empty"}, "app-sync": {"prune"},
    "app-get": {"refresh", "hard-refresh"}, "app-rollback": set(),
}
TAKES_PAIRS = ("set-image", "set-env", "annotate", "label")
SHELL = {"&&", "||", "|", ";", "&", ">", ">>", "<"}
_AMOUNT = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([KMGTPE]i|[numkMGTPE]|[eE][+-]?\d+)?")
WORKLOADS = ("Deployment", "StatefulSet", "DaemonSet")
MAX_STEPS = 40


@dataclass
class Step:
    line: str
    op: str
    args: list = field(default_factory=list)
    flags: dict = field(default_factory=dict)

    @property
    def is_restart(self):
        return self.op == "rollout" and self.args[:1] == ["restart"]

    @property
    def only_acts(self):
        """Changes no declared field, so there is nothing to carry into Git."""
        return self.is_restart or self.op == "delete" and _kind_of(self.args[0]) == "Pod"


def _kind_of(word):
    word = word.split("/")[0].lower()
    return ALIASES.get(word) or ALIASES.get(word.split(".")[0])


def _split(line):
    try:
        lexer = shlex.shlex(line, posix=True, punctuation_chars=False)
        lexer.whitespace_split = True
        return list(lexer)
    except ValueError as e:
        raise InputError(f"'{line[:80]}': {e}") from None


def _flags(words):
    args, flags = [], {}
    i = 0
    while i < len(words):
        w = words[i]
        i += 1
        if not w.startswith("-") or w == "-":
            args.append(w)
            continue
        name, eq, value = w.lstrip("-").partition("=")
        name = SHORT.get(name, name)
        if not eq:
            if name in SWITCHES:
                value = "true"
            elif i < len(words):
                value = words[i]
                i += 1
            else:
                raise InputError(f"flag {w} has no value")
        flags.setdefault(name, []).append(value)
    return args, flags


def parse(text):
    if len(text) > 20_000:
        raise InputError("the runbook is longer than 20 kB")
    steps = []
    for line in re.sub(r"\\\n\s*", " ", text).splitlines():
        words = _split(line)
        if words:
            steps.append(_step(line.strip(), words))
    if len(steps) > MAX_STEPS:
        raise InputError(f"the runbook has more than {MAX_STEPS} commands")
    return steps


def _step(line, words):
    tool, rest = words[0], words[1:]
    if SHELL & set(words):
        raise InputError(f"'{line[:80]}': write one command per line, without {min(SHELL & set(words))}")
    if tool == "wait":
        m = re.fullmatch(r"(\d+)(s|m|h)", rest[0]) if len(rest) == 1 else None
        if not m:
            raise InputError(f"'{line}': write wait 90s, wait 12m or wait 2h")
        return Step(line, "wait", [min(int(m[1]) * {"s": 1, "m": 60, "h": 3600}[m[2]], 86400)])
    if tool == "git":
        if rest in (["merge", "hotfix"], ["revert", "HEAD"]):
            return Step(line, "git-" + rest[0])
        raise InputError(f"'{line}': only 'git merge hotfix' and 'git revert HEAD' are understood")
    args, flags = _flags(rest)
    if tool == "argocd":
        if len(args) >= 3 and args[0] == "app" and args[1] in ("set", "sync", "rollback", "get"):
            return _checked(Step(line, "app-" + args[1], args[2:], flags))
        raise InputError(f"'{line}': only argocd app set, sync, get --refresh and rollback are understood")
    if tool != "kubectl":
        raise InputError(f"'{line[:80]}': a line starts with kubectl, argocd, git or wait")
    if args[:1] == ["set"] and args[1:2] and args[1] in ("image", "env", "resources"):
        return _target(Step(line, "set-" + args[1], args[2:], flags))
    if args[:1] and args[0] in ("scale", "patch", "delete", "annotate", "label"):
        return _target(Step(line, args[0], args[1:], flags))
    if args[:1] == ["rollout"] and args[1:2] and args[1] in ("undo", "restart"):
        step = _target(Step(line, "rollout", args[2:], flags))
        step.args.insert(0, args[1])
        return step
    verb = " ".join(args[:2]) or "(nothing)"
    raise InputError(f"kubectl {verb} cannot be replayed. Use set image, set env, set resources, scale, patch, "
                     "rollout undo, rollout restart, annotate, label or delete")


def _checked(step):
    unknown = [f for f in step.flags if f not in ANYWHERE | FLAGS[step.op]]
    if unknown:
        raise InputError(f"'{step.line[:80]}': --{unknown[0]} is not replayed here. Leave it out")
    if len(step.args) > 1 and step.op not in (*TAKES_PAIRS, "app-rollback"):
        raise InputError(f"'{step.line[:80]}': name one object per command")
    return step


def _target(step):
    """Accept both `deployment/x` and `deployment x`."""
    if step.args and "/" not in step.args[0] and len(step.args) > 1:
        step.args = [f"{step.args[0]}/{step.args[1]}", *step.args[2:]]
    if not step.args or "/" not in step.args[0] or not step.args[0].split("/")[1]:
        raise InputError(f"'{step.line}': name the object, for example deployment/api")
    if not _kind_of(step.args[0]):
        raise InputError(f"'{step.line}': kind '{step.args[0].split('/')[0]}' is not known here")
    return _checked(step)


def find(step, objs, where="live objects"):
    word = step.args[1] if step.op == "rollout" else step.args[0]
    kind, name = _kind_of(word), word.split("/", 1)[1]
    hits = [k for k in objs if k[1] == kind and k[2] == name]
    if not hits:
        raise InputError(f"{kind} {name} is not in the {where}")
    ns = (step.flags.get("namespace") or [None])[0]
    have = objs[hits[0]]["metadata"].get("namespace")
    if ns and have and ns != have:
        raise InputError(f"{kind} {name} is in namespace {have}, not {ns}")
    return hits[0]


def _pod_spec(obj):
    spec = obj.get("spec") or {}
    template = ((spec.get("jobTemplate") or {}).get("spec") or spec).get("template") or {}
    pod = template.get("spec")
    if not isinstance(pod, dict) or not isinstance(pod.get("containers"), list) \
            or not all(isinstance(c, dict) and c.get("name") for c in pod["containers"]):
        raise InputError(f"{obj['kind']} {obj['metadata']['name']} has no containers to change")
    return pod


def _containers(obj, step):
    pod = _pod_spec(obj)
    want = (step.flags.get("container") or ["*"])[0]
    hits = [c for c in pod["containers"] if want in ("*", c["name"])]
    if not hits:
        raise InputError(f"'{step.line}': no container '{want}' in {obj['metadata']['name']}")
    return hits


def _pairs(words, step):
    out = {}
    for w in words:
        k, eq, v = w.partition("=")
        if eq and k:
            out[k] = v
        elif w.endswith("-") and len(w) > 1:
            out[w[:-1]] = None
        else:
            raise InputError(f"'{step.line}': '{w}' should be NAME=value or NAME-")
    if not out:
        raise InputError(f"'{step.line}': nothing to set")
    return out


def carry_out(step, objs, previous, where="live objects"):
    """Do one kubectl step on `objs` in place. Returns the key of the object it touched."""
    if step.op == "delete" and _kind_of(step.args[0]) == "Pod":
        return None
    key = find(step, objs, where)
    if step.op == "delete":
        del objs[key]
        return key
    obj = objs[key] = copy.deepcopy(objs[key])
    before = copy.deepcopy(obj)
    _DO[step.op](step, obj, key, previous)
    _admit(before, obj, key)
    return key


def _admit(before, obj, key):
    """What the API server refuses, for the mistakes that are easy to make in an outage."""
    if key[1] == "ConfigMap":
        for k, v in (obj.get("data") or {}).items():
            if not isinstance(v, str):
                raise InputError(f"the API server refuses this: ConfigMap value {k} must be text, so put it in quotes")
    if key[1] == "HorizontalPodAutoscaler":
        spec = obj.get("spec") or {}
        low, high = spec.get("minReplicas"), spec.get("maxReplicas")
        if isinstance(low, int) and isinstance(high, int) and low > high:
            raise InputError(f"the API server refuses this: minReplicas {low} is above maxReplicas {high}")
    if key[1] in WORKLOADS and obj != before:
        for c in _pod_spec(obj)["containers"]:
            _admit_container(c)


def _admit_container(c):
    res = c.get("resources") or {}
    limits, requests = res.get("limits") or {}, res.get("requests") or {}
    for v in (*limits.values(), *requests.values()):
        if not _AMOUNT.fullmatch(str(v)):
            raise InputError(f"the API server refuses this: '{v}' is not a quantity. Write 2Gi, 512Mi or 250m")
    for k, v in requests.items():
        want, most = quantity(v), quantity(limits.get(k))
        if want is not None and most is not None and want > most:
            raise InputError(f"the API server refuses this: in container {c['name']} the {k} request of {v} "
                             f"is above the limit of {limits[k]}")
    for e in c.get("env") or []:
        if not isinstance(e.get("value", ""), str):
            raise InputError(f"the API server refuses this: variable {e.get('name')} must be text, so put it in quotes")


def _set_image(step, obj, key, previous):
    pairs = _pairs(step.args[1:], step)
    containers = _pod_spec(obj)["containers"]
    for name, image in pairs.items():
        hits = [c for c in containers if name in ("*", c["name"])]
        if not hits or not image:
            raise InputError(f"'{step.line}': no container '{name}' in {key[2]}")
        for c in hits:
            c["image"] = image


def _set_env(step, obj, key, previous):
    for c in _containers(obj, step):
        env = list(c.get("env") or [])
        for name, value in _pairs(step.args[1:], step).items():
            at = next((i for i, e in enumerate(env) if e.get("name") == name), None)
            if value is None:
                env = [e for e in env if e.get("name") != name]
            elif at is None:
                env.append({"name": name, "value": value})
            else:
                env[at] = {"name": name, "value": value}
        if env:
            c["env"] = env
        else:
            c.pop("env", None)


def _set_resources(step, obj, key, previous):
    if not step.flags.get("limits") and not step.flags.get("requests"):
        raise InputError(f"'{step.line}': give --limits or --requests")
    for c in _containers(obj, step):
        res = copy.deepcopy(c.get("resources") or {})
        for part in ("limits", "requests"):
            for text in step.flags.get(part, []):
                values = {k: v for k, v in _pairs(text.split(","), step).items() if v is not None}
                res[part] = (res.get(part) or {}) | values
        c["resources"] = res


def _scale(step, obj, key, previous):
    n = (step.flags.get("replicas") or [""])[0]
    if not n.isdigit() or int(n) > 10_000 or key[1] not in ("Deployment", "StatefulSet"):
        raise InputError(f"'{step.line}': scale a Deployment or StatefulSet with --replicas=N")
    obj.setdefault("spec", {})["replicas"] = int(n)


def _rollout(step, obj, key, previous):
    if key[1] not in WORKLOADS:
        raise InputError(f"'{step.line}': {key[1]} has no rollout")
    if step.args[0] == "restart":
        return
    if "to-revision" in step.flags:
        raise InputError("rollout undo goes back one step here: leave out --to-revision")
    before = previous.get(key)
    if not before:
        raise InputError(f"rollout undo needs the earlier version of {key[1]} {key[2]}: "
                         "paste it under Previous Git manifests")
    obj["spec"]["template"] = copy.deepcopy(before["spec"]["template"])


def _patch(step, obj, key, previous):
    how = (step.flags.get("type") or ["strategic"])[0]
    try:
        patch = json.loads((step.flags.get("patch") or [""])[0])
    except (ValueError, RecursionError):
        raise InputError(f"'{step.line[:80]}': -p is not valid JSON") from None
    if how == "json":
        if not isinstance(patch, list):
            raise InputError("a json patch is a list of operations")
        for op in patch:
            _json_op(obj, op)
    elif not isinstance(patch, dict):
        raise InputError("a merge patch is a JSON object")
    elif how == "merge":
        _merge_patch(obj, patch)
    elif how != "strategic":
        raise InputError(f"unknown patch type '{how}'")
    elif not uses_strategic_merge(obj):
        raise InputError(f"kubectl refuses a strategic patch on {key[1]}: add --type merge")
    else:
        if '"$' in json.dumps(patch):
            raise InputError("$patch directives are not replayed: use --type json")
        _drop_nulls(obj, patch)
        obj.update(three_way({}, patch, obj, True))
    if (group(obj), obj.get("kind"), obj.get("metadata", {}).get("name")) != key:
        raise InputError("a patch cannot rename an object")
    if key[1] in WORKLOADS:
        _pod_spec(obj)


def _drop_nulls(node, patch):
    """Take null keys out of the patch and out of the object, through lists merged by key."""
    for k in list(patch):
        v, have = patch[k], node.get(k) if isinstance(node, dict) else None
        if v is None:
            del patch[k]
            if isinstance(node, dict):
                node.pop(k, None)
        elif isinstance(v, dict):
            _drop_nulls(have, v)
        elif isinstance(v, list) and k in MERGE_KEYS and isinstance(have, list):
            name = MERGE_KEYS[k]
            for item in (i for i in v if isinstance(i, dict)):
                match = next((h for h in have if isinstance(h, dict) and h.get(name) == item.get(name)), None)
                _drop_nulls(match, item)


def _merge_patch(node, patch):
    for k, v in patch.items():
        if v is None:
            node.pop(k, None)
        elif isinstance(v, dict):
            if not isinstance(node.get(k), dict):
                node[k] = {}
            _merge_patch(node[k], v)
        else:
            node[k] = v


def _json_op(obj, op):
    kind = op.get("op") if isinstance(op, dict) else None
    path = str(op.get("path", "")) if kind else ""
    parts = [p.replace("~1", "/").replace("~0", "~") for p in path.split("/")[1:]]
    if kind not in ("add", "replace", "remove") or not parts:
        raise InputError("a json patch operation is add, replace or remove with a path")
    try:
        node = obj
        for p in parts[:-1]:
            node = node[int(p)] if isinstance(node, list) else node[p]
        last = parts[-1]
        if isinstance(node, list):
            if kind == "add":
                node.insert(len(node) if last == "-" else int(last), op["value"])
            elif kind == "replace":
                node[int(last)] = op["value"]
            else:
                node.pop(int(last))
        elif kind == "remove":
            del node[last]
        elif kind == "replace" and last not in node:
            raise KeyError(last)
        else:
            node[last] = op["value"]
    except (KeyError, IndexError, ValueError, TypeError, AttributeError):
        raise InputError(f"json patch path {path} is not in the object, or value is missing") from None


def _mark(step, obj, key, previous):
    where = "annotations" if step.op == "annotate" else "labels"
    marks = dict(obj["metadata"].get(where) or {})
    for k, v in _pairs(step.args[1:], step).items():
        if v is None:
            marks.pop(k, None)
        elif k in marks and marks[k] != v and "overwrite" not in step.flags:
            raise InputError(f"kubectl refuses to change the existing '{k}' without --overwrite")
        else:
            marks[k] = v
    obj["metadata"][where] = marks
    if not marks:
        del obj["metadata"][where]


_DO = {"set-image": _set_image, "set-env": _set_env, "set-resources": _set_resources, "scale": _scale,
       "rollout": _rollout, "patch": _patch, "annotate": _mark, "label": _mark}


def parse_fix(text):
    steps = parse(text)
    if not steps:
        raise InputError("type the kubectl command you are about to run")
    other = next((s for s in steps if s.op == "wait" or s.op.startswith(("app-", "git-"))), None)
    if other:
        raise InputError(f"'{other.line}' belongs in the runbook. The fix itself is kubectl only")
    if any(_kind_of(s.args[1] if s.op == "rollout" else s.args[0]) == "Application" for s in steps):
        raise InputError("The fix changes the workload. Changes to an Application belong in the runbook")
    return steps
