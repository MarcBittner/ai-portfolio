"""Patches: how they are applied, the routine ones, and the recipes that a person must approve."""
import copy
import re

from .checks import (
    AZURE_LABEL,
    IDENTITY,
    SERVED,
    Finding,
    _classes_for,
    check,
    claims,
    containers,
    host,
    identity_kind,
    pod_labels,
    pointer,
    ref,
    registry,
    sa_users,
    security_gaps,
)
from .load import POD_AT, Site, check_shape, pod_spec

OPTIONAL = "install.example/optional-env"
OFF_SWITCH = "install.example/off-switch"
OBJECTS = "install.example/object-store"
MAX_OPS = 40


class BadPatch(ValueError):
    pass


def _walk(node, path: str):
    if not isinstance(path, str) or not path.startswith("/"):
        raise BadPatch(f"Path {path!r} must start with /.")
    parts = [p.replace("~1", "/").replace("~0", "~") for p in path[1:].split("/")]
    for p in parts[:-1]:
        try:
            node = node[_index(node, p)]
        except (KeyError, IndexError, TypeError):
            raise BadPatch(f"{path} does not exist.") from None
    return node, parts[-1]


def _index(node, part: str):
    if isinstance(node, list):
        if not re.fullmatch(r"0|[1-9]\d{0,3}", part):
            raise BadPatch(f"{part!r} is not a position in a list.")
        return int(part)
    if not isinstance(node, dict):
        raise BadPatch(f"Nothing can be below {part!r}.")
    return part


def _op(doc: dict, op) -> None:
    if not isinstance(op, dict) or op.get("op") not in ("add", "remove", "replace"):
        raise BadPatch("Each step needs op: add, remove or replace.")
    if op["op"] != "remove" and "value" not in op:
        raise BadPatch(f"The {op['op']} step at {op.get('path')} has no value.")
    node, last = _walk(doc, op.get("path"))
    if op["op"] == "add" and isinstance(node, list):
        at = len(node) if last == "-" else _index(node, last)
        if at > len(node):
            raise BadPatch(f"{op['path']} is past the end of the list.")
        node.insert(at, copy.deepcopy(op["value"]))
        return
    key = _index(node, last)
    present = key < len(node) if isinstance(node, list) else key in node
    if op["op"] != "add" and not present:
        raise BadPatch(f"{op['path']} does not exist.")
    if op["op"] == "remove":
        del node[key]
    else:
        node[key] = copy.deepcopy(op["value"])


def apply(docs: list[dict], patches, limit: int | None = None) -> list[dict]:
    """New list; only the resources a patch touches are copied."""
    if not isinstance(patches, list) or not patches:
        raise BadPatch("There is no patch.")
    out, steps = list(docs), 0
    for p in patches:
        target = p.get("target") if isinstance(p, dict) else None
        if not isinstance(target, dict):
            raise BadPatch("Each patch needs a target with kind and name.")
        name = f"{target.get('kind')}/{target.get('name')}"
        at = next((i for i, d in enumerate(out) if ref(d) == name), None)
        if at is None:
            raise BadPatch(f"The release has no {name}.")
        if p.get("delete") is True:
            del out[at]
            continue
        if not isinstance(p.get("ops"), list) or not p["ops"]:
            raise BadPatch(f"The patch for {name} has no ops.")
        steps += len(p["ops"])
        if limit and steps > limit:
            raise BadPatch(f"More than {limit} steps.")
        doc = out[at] = copy.deepcopy(out[at])
        for op in p["ops"]:
            _op(doc, op)
        if ref(doc) != name:
            raise BadPatch("A patch may not rename a resource.")
        try:
            check_shape(doc)
        except (ValueError, AttributeError, TypeError, KeyError) as exc:
            raise BadPatch(f"Afterwards the resource is broken: {exc}") from None
    return out


def _patch(name: str, *ops, delete: bool = False) -> dict:
    kind, _, rest = name.partition("/")
    return {"target": {"kind": kind, "name": rest}, **({"delete": True} if delete else {"ops": list(ops)})}


def _set(path, value, op="replace"):
    return {"op": op, "path": path, "value": value}


def _new_fields(kind: str, a: str, b: str) -> bool:
    """These two changed their fields between versions, so a new apiVersion alone gives a broken resource."""
    return kind == "Ingress" or (kind == "PriorityLevelConfiguration" and any(v.endswith("v1beta2") for v in (a, b)))


def _api(docs, site, f, doc):
    for (version, kind), (first, last) in SERVED.items():
        if kind == doc["kind"] and first <= site.minor <= (last or 99) and version != doc["apiVersion"] \
                and not _new_fields(kind, version, doc["apiVersion"]):
            return [_patch(f.resource, _set("/apiVersion", version))]
    return None


def _image(docs, site, f, doc):
    c = next(c for c, p in containers(doc) if f"{p}/image" == f.path)
    if not site.mirror:
        return None
    source = registry(c["image"])
    return [_patch(f.resource, _set(f.path, f"{site.mirror}/{c['image'].removeprefix(source + '/')}"))]


def _storage(docs, site, f, doc):
    claim = next(c for c, p in claims(doc) if p == f.path)
    fits = _classes_for(claim, site)
    return [_patch(f.resource, _set(f.path, fits[0], "add"))] if fits else None


def _ingress(docs, site, f, doc):
    return [_patch(f.resource, _set(f.path, site.ingress[0], "add"))] if site.ingress else None


def _lb(docs, site, f, doc):
    way_in = next((d for d in docs if d["kind"] == "Ingress" and d["spec"].get("rules")
                   and isinstance(d["spec"]["rules"][0].get("http", {}).get("paths"), list)), None)
    ports = doc["spec"].get("ports", [])
    if not way_in or not ports:
        return None
    name = doc["metadata"]["name"]
    rule = {"path": f"/{name}", "pathType": "Prefix",
            "backend": {"service": {"name": name, "port": {"number": ports[0].get("port")}}}}
    return [_patch(f.resource, _set("/spec/type", "ClusterIP")),
            _patch(ref(way_in), _set("/spec/rules/0/http/paths/-", rule, "add"))]


def _crd(docs, site, f, doc):
    # Monitoring rules are read by the monitoring system alone. Any other unknown kind may be needed to run.
    return [_patch(f.resource, delete=True)] if doc["apiVersion"].startswith("monitoring.coreos.com/") else None


def _security(docs, site, f, doc):
    ops = []
    for c, path in containers(doc):
        own = copy.deepcopy(c.get("securityContext", {}))
        own.setdefault("allowPrivilegeEscalation", False)
        own.setdefault("runAsNonRoot", True)
        own.setdefault("seccompProfile", {"type": "RuntimeDefault"})
        own["capabilities"] = {**own.get("capabilities", {}), "drop": ["ALL"]}
        if own != c.get("securityContext"):
            ops.append(_set(f"{path}/securityContext", own, "add"))
    if not ops:
        return None
    after = next(d for d in apply(docs, [_patch(f.resource, *ops)]) if ref(d) == f.resource)
    # What is left, such as a root user or a hostPath, is not a missing line but how the software works.
    return None if security_gaps(after, site.pod_security) else [_patch(f.resource, *ops)]


def _egress(docs, site, f, doc):
    env = _env_at(doc, f.path)
    old = host(env["value"])
    if old in site.replace_hosts:
        value = re.sub(re.escape(old), lambda _: site.replace_hosts[old], env["value"], count=1, flags=re.I)
        return [_patch(f.resource, _set(f"{f.path}/value", value))]
    if f.subject in _words(doc, OPTIONAL):
        return [_patch(f.resource, {"op": "remove", "path": f.path})]
    return None


def _region(docs, site, f, doc):
    return [_patch(f.resource, _set(f.path, site.regions[0]))] if site.regions else None


def _sidecar(docs, site, f, doc):
    where = f.path.removesuffix("/restartPolicy")
    c = next(c for c, p in containers(doc) if p == where)
    base = pointer(*POD_AT[doc["kind"]])
    only = len(pod_spec(doc)["initContainers"]) == 1
    return [_patch(f.resource, _set(f"{base}/containers/-", {k: v for k, v in c.items() if k != "restartPolicy"}, "add"),
                   {"op": "remove", "path": f"{base}/initContainers" if only else where})]


def _node(docs, site, f, doc):
    return [_patch(f.resource, {"op": "remove", "path": f.path})]


def _identity(docs, site, f, doc):
    target = site.identity
    if doc["kind"] == "ServiceAccount":
        if target.kind != "none" and not target.ref:
            return None
        ops = [{"op": "remove", "path": pointer("metadata", "annotations", IDENTITY[identity_kind(doc)])}]
        if target.kind != "none":
            ops.append(_set(pointer("metadata", "annotations", IDENTITY[target.kind]), target.ref, "add"))
        out = [_patch(f.resource, *ops)]
        users = sa_users(docs, doc["metadata"]["name"]) if target.kind == "azure" else []
    else:
        out, users = [], [doc]
    for d in users:
        if pod_labels(d).get(AZURE_LABEL) != "true":
            at, outer = POD_AT[d["kind"]][:-1], d
            for key in at:
                outer = outer[key]
            meta, label = pointer(*at, "metadata"), {AZURE_LABEL: "true"}
            out.append(_patch(ref(d), _set(f"{meta}{pointer('labels', AZURE_LABEL)}", "true", "add") if pod_labels(d)
                              else _set(f"{meta}/labels", label, "add") if outer.get("metadata")
                              else _set(meta, {"labels": label}, "add")))
    return out


ROUTINE = {"api": _api, "image": _image, "storage": _storage, "ingress": _ingress, "lb": _lb, "crd": _crd,
           "security": _security, "egress": _egress, "region": _region, "sidecar": _sidecar, "node": _node,
           "identity": _identity}


def _words(doc, note) -> list[str]:
    return re.findall(r"[A-Za-z_][\w]*", doc["metadata"].get("annotations", {}).get(note, ""))


def _env_at(doc, path):
    return next(c["env"][int(path.rsplit("/", 1)[1])] for c, p in containers(doc) if path.startswith(p + "/env/"))


def routine(docs: list[dict], site: Site, f: Finding) -> list[dict] | None:
    """A patch that does not change what the software does, or None."""
    doc = next(d for d in docs if ref(d) == f.resource)
    return ROUTINE[f.kind](docs, site, f, doc) if f.kind in ROUTINE else None


def confirm(docs: list[dict], site: Site, f: Finding) -> str:
    """What a routine patch leaves for a person to do or test at the site. The checks read files and cannot see it."""
    if f.kind == "egress":
        doc = next(d for d in docs if ref(d) == f.resource)
        local = site.replace_hosts.get(host(_env_at(doc, f.path)["value"]))
        return f"Test that {local} answers the same calls." if local else \
            "The setting is left out. The release says it can run without it."
    if f.kind == "identity":
        return "Cloud rights end here. Give the pods access another way if they need it." if site.identity.kind == "none" \
            else "Give the site's own account the same rights."
    return {
        "image": "Copy the image to the site's registry first.",
        "security": "Test that the image starts without root.",
        "lb": "The service moves to its own path on the ingress. Clients need the new address.",
        "crd": "The rule is left out here. Monitor this another way.",
        "region": f"Check that the software accepts {', '.join(site.regions[:1])} as a region.",
        "sidecar": "It no longer starts before the main container. Test the start.",
        "node": "Check that a node here is large enough.",
    }.get(f.kind, "")


def switches(doc) -> dict:
    """What the release itself says it can do without."""
    notes = doc["metadata"].get("annotations", {})
    off = re.fullmatch(r"\s*(\w+)=(\S+) removes (\w+)\s*", notes.get(OFF_SWITCH, ""))
    store = re.fullmatch(r"\s*(\w+)=(\S+) with (\w+)\s*", notes.get(OBJECTS, ""))
    return {"optional": _words(doc, OPTIONAL), "off": off.groups() if off else None,
            "store": store.groups() if store else None}


def _env_ops(c, path, name, value):
    for i, e in enumerate(c.get("env", [])):
        if e["name"] == name:
            return _set(f"{path}/env/{i}", {"name": name, "value": value})
    if "env" in c:
        return _set(f"{path}/env/-", {"name": name, "value": value}, "add")
    return _set(f"{path}/env", [{"name": name, "value": value}], "add")


def recipe(docs: list[dict], site: Site, f: Finding) -> list[dict] | None:
    """A patch that uses a switch the release offers. It changes behaviour, so a person approves it."""
    doc = next(d for d in docs if ref(d) == f.resource)
    has = switches(doc)
    if f.kind == "egress" and has["off"] and has["off"][2] == f.subject:
        name, value, _ = has["off"]
        c, path = next((c, p) for c, p in containers(doc) if f.path.startswith(p + "/env/"))
        return [_patch(f.resource, _env_ops(c, path, name, value), {"op": "remove", "path": f.path})]
    if f.kind == "shared" and has["store"] and site.object_store:
        name, value, endpoint = has["store"]
        volume = pod_spec(doc)["volumes"][int(f.path.rsplit("/", 1)[1])]["name"]
        ops = []
        for c, path in containers(doc):
            mounts = c.get("volumeMounts", [])
            hits = [i for i, m in enumerate(mounts) if m["name"] == volume]
            if hits:
                ops.append(_env_ops(c, path, name, value))
                ops.append(_set(f"{path}/env/-", {"name": endpoint, "value": site.object_store}, "add"))
                ops += [{"op": "remove", "path": f"{path}/volumeMounts/{i}"} for i in reversed(hits)]
        ops.append({"op": "remove", "path": f.path})
        out = [_patch(f.resource, *ops)]
        others = [d for d in docs if d is not doc and any(
            v.get("persistentVolumeClaim", {}).get("claimName") == f.subject for v in (pod_spec(d) or {}).get("volumes", []))]
        return out if others else [*out, _patch(f"PersistentVolumeClaim/{f.subject}", delete=True)]
    return None


def _round(docs, site, found) -> tuple[list[dict], list[dict], set[str]]:
    """Patch the first problem of each resource. Patches for different resources do not shift each other's paths."""
    patches, tried = [], set()
    for f in {f.resource: f for f in reversed(found)}.values():
        tried.add(f.key)
        patch = routine(docs, site, f)
        if patch:
            docs = apply(docs, patch)
            patches += patch
    return docs, patches, tried


def repair(docs: list[dict], site: Site, kinds: set[str], approved: list[list[dict]] = ()) -> tuple:
    """Apply approved patches, then routine ones of these kinds, until a new check finds no more to do."""
    patches: list[dict] = []
    for p in approved:
        docs = apply(docs, p)
        patches += p
    stuck: set[str] = set()
    left = check(docs, site)
    while todo := [f for f in left if f.kind in kinds and f.key not in stuck]:
        after, new, tried = _round(docs, site, todo)
        found = check(after, site)
        failed = tried & {f.key for f in found}
        if failed:
            # Take the round back, so that no patch that did not help stays in the overlay.
            stuck |= failed
            continue
        docs, left = after, found
        patches += new
    return docs, patches, left
