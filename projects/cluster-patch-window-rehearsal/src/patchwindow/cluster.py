"""Read `kubectl get ... -o yaml` output, keep only the fields the rehearsal needs, and index them."""

import copy
import json
import math
import re
from datetime import datetime
from statistics import median

import yaml

COMMAND = "kubectl get nodes,pods,pdb,pv,pvc,deploy,rs,sts -A -o yaml"
MAX_NODES, MAX_PODS = 60, 1500
MIRROR = "kubernetes.io/config.mirror"
HASHES = ("pod-template-hash", "controller-revision-hash", "statefulset.kubernetes.io/pod-name", "apps.kubernetes.io/pod-index")
TOPOLOGY = "topology.kubernetes.io/"
NAME = re.compile(r"[a-z0-9A-Z]([a-z0-9A-Z.:_-]{0,251}[a-z0-9A-Z])?")
UNITS = {"": 1, "m": 1e-3, "u": 1e-6, "n": 1e-9, "k": 1e3, "M": 1e6, "G": 1e9, "T": 1e12, "P": 1e15,
         "Ki": 2**10, "Mi": 2**20, "Gi": 2**30, "Ti": 2**40, "Pi": 2**50}


class DumpError(ValueError):
    pass


def read_dump(text):
    """All objects in a YAML or JSON text: single objects, lists and multi-document files."""
    try:
        docs = [json.loads(text)]
    except ValueError:
        try:
            docs = list(yaml.load_all(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)))
        except (yaml.YAMLError, ValueError, RecursionError) as e:
            where = getattr(e, "problem_mark", None)
            raise DumpError(f"This is not YAML or JSON{f' (line {where.line + 1})' if where else ''}. Paste the output of: {COMMAND}") from None
        except TypeError:
            raise DumpError("This YAML uses a list or map as a key, which kubectl never writes.") from None
    except RecursionError:
        raise DumpError("This JSON is nested too deeply to be kubectl output.") from None
    found = []
    for d in docs:
        if isinstance(d, dict) and isinstance(d.get("items"), list):
            kind = str(d.get("kind", "")).removesuffix("List")
            found += [{"kind": kind, **i} for i in d["items"] if isinstance(i, dict)]
        elif isinstance(d, dict) and d.get("kind"):
            found.append(d)
    return found


def pick(source, *keys):
    return {k: source[k] for k in keys if source.get(k) not in (None, [], {}, "")}


def _slim_pod(o):
    m, spec, status = o["metadata"], o["spec"], o.get("status") or {}
    owner = next((r for r in m.get("ownerReferences") or [] if r.get("controller")), None)

    def box(c):
        ports = [pick(p, "hostPort", "protocol", "hostIP") for p in c.get("ports") or [] if p.get("hostPort")]
        return {"name": c.get("name", ""), "resources": pick(c.get("resources") or {}, "requests"),
                **({"ports": ports} if ports else {}), **pick(c, "restartPolicy")}

    out = {"kind": "Pod", "metadata": pick(m, "name", "namespace", "labels", "deletionTimestamp"),
           "spec": pick(spec, "nodeName", "nodeSelector", "affinity", "tolerations", "topologySpreadConstraints",
                        "terminationGracePeriodSeconds", "priority", "overhead"),
           "status": pick(status, "phase")}
    if owner:
        out["metadata"]["ownerReferences"] = [pick(owner, "apiVersion", "kind", "name", "controller")]
    if MIRROR in (m.get("annotations") or {}):
        out["metadata"]["annotations"] = {MIRROR: "yes"}
    out["spec"]["containers"] = [box(c) for c in spec.get("containers") or []]
    if spec.get("initContainers"):
        out["spec"]["initContainers"] = [box(c) for c in spec["initContainers"]]
    if (spec.get("resources") or {}).get("requests"):
        out["spec"]["resources"] = pick(spec["resources"], "requests")
    volumes = [pick(v, "name", "persistentVolumeClaim") | ({"emptyDir": {}} if "emptyDir" in v else {})
               for v in spec.get("volumes") or [] if "persistentVolumeClaim" in v or "emptyDir" in v]
    if volumes:
        out["spec"]["volumes"] = volumes
    out["status"]["conditions"] = [pick(c, "type", "status", "lastTransitionTime") for c in status.get("conditions") or []
                                   if c.get("type") in ("PodScheduled", "Ready")]
    out["status"]["containerStatuses"] = [
        {"name": c.get("name", ""), "restartCount": c.get("restartCount", 0),
         "state": {"waiting": {"reason": c["state"]["waiting"].get("reason", "")}} if (c.get("state") or {}).get("waiting") else {}}
        for c in status.get("containerStatuses") or []]
    return out


def slim(objects):
    """Drop everything else, so images, commands, environment values and annotations go no further."""
    out = []
    for o in objects:
        kind = o.get("kind")
        try:
            m, spec = o.get("metadata") or {}, o.get("spec") or {}
            if kind == "Pod":
                out.append(_slim_pod(o))
            elif kind == "Node":
                conditions = [pick(c, "type", "status") for c in o["status"].get("conditions") or [] if c.get("type") == "Ready"]
                out.append({"kind": kind, "metadata": pick(m, "name", "labels"), "spec": pick(spec, "taints", "unschedulable"),
                            "status": {**pick(o["status"], "allocatable"), "conditions": conditions}})
            elif kind == "PodDisruptionBudget":
                kept = {k: spec[k] for k in ("minAvailable", "maxUnavailable", "unhealthyPodEvictionPolicy", "selector") if k in spec}
                out.append({"kind": kind, "metadata": pick(m, "name", "namespace"), "spec": kept})
            elif kind == "PersistentVolume":
                out.append({"kind": kind, "metadata": pick(m, "name"), "spec": pick(spec, "nodeAffinity")})
            elif kind == "PersistentVolumeClaim":
                out.append({"kind": kind, "metadata": pick(m, "name", "namespace"), "spec": pick(spec, "volumeName")})
            elif kind in ("Deployment", "ReplicaSet", "StatefulSet"):
                kept = {"kind": kind, "metadata": pick(m, "name", "namespace"), "spec": {"replicas": spec.get("replicas", 1), **pick(spec, "selector")}}
                owner = next((r for r in m.get("ownerReferences") or [] if r.get("controller")), None)
                if owner:
                    kept["metadata"]["ownerReferences"] = [pick(owner, "kind", "name", "controller")]
                if kind != "ReplicaSet" or kept["spec"]["replicas"]:
                    out.append(kept)
        except (KeyError, TypeError, AttributeError, ValueError):
            raise DumpError(f"Could not read {kind} {_name_of(o)}: a field is missing or has the wrong type.") from None
    return out


def _name_of(o):
    m = o.get("metadata")
    return str(m.get("name", "without a name"))[:80] if isinstance(m, dict) else "without a name"


def quantity(value):
    found = re.fullmatch(r"([0-9.]+(?:[eE][+-]?[0-9]+)?)([a-zA-Z]*)", str(value))
    if not found or found[2] not in UNITS:
        raise DumpError(f"'{str(value)[:40]}' is not a Kubernetes quantity.")
    return float(found[1]) * UNITS[found[2]]


def _add(into, requests):
    for k, v in (requests or {}).items():
        into[k] = into.get(k, 0) + quantity(v)


def pod_requests(spec):
    """Sidecars add to the containers; plain init containers run one at a time before them."""
    total, start = {}, {}
    for c in spec.get("containers") or []:
        _add(total, c.get("resources", {}).get("requests"))
    side = {}
    for c in spec.get("initContainers") or []:
        one = dict(side)
        _add(one, c.get("resources", {}).get("requests"))
        for k, v in one.items():
            start[k] = max(start.get(k, 0), v)
        if c.get("restartPolicy") == "Always":
            side = one
    for k, v in side.items():
        total[k] = total.get(k, 0) + v
    for k, v in start.items():
        total[k] = max(total.get(k, 0), v)
    for k, v in (spec.get("resources", {}).get("requests") or {}).items():
        total[k] = quantity(v)
    _add(total, spec.get("overhead"))
    return total


def _seconds_to_ready(status):
    when = {c["type"]: c for c in status.get("conditions", [])}
    if when.get("Ready", {}).get("status") != "True" or any(c["restartCount"] for c in status.get("containerStatuses", [])):
        return None
    try:
        a, b = (datetime.fromisoformat(when[k]["lastTransitionTime"]) for k in ("PodScheduled", "Ready"))
    except (KeyError, ValueError):
        return None
    took = (b - a).total_seconds()
    return took if 0 < took <= 3600 else None


class Workload:
    """The controller behind a set of pods, as a person names it: the Deployment, not its ReplicaSet."""

    def __init__(self, key, kind):
        self.key, self.kind, self.replicas, self.start = key, kind, 0, None
        self.serves = kind not in ("DaemonSet", "Job", "Node", "")


class Site:
    """An indexed, read-only cluster. `Sim` copies what it changes."""

    def __init__(self, objects, default_start=120):
        try:
            self._load(objects, default_start)
        except DumpError:
            raise
        except (KeyError, TypeError, AttributeError, ValueError, OverflowError) as e:
            raise DumpError(f"The dump has a field of the wrong shape ({type(e).__name__}: {str(e)[:80]}).") from None

    def _load(self, objects, default_start):
        by = {}
        for o in objects:
            name, ns = o["metadata"]["name"], o["metadata"].get("namespace", "")
            for text in (name, ns or "x"):
                if not isinstance(text, str) or not NAME.fullmatch(text):
                    raise DumpError(f"'{str(text)[:60]}' is not a Kubernetes name.")
            by.setdefault(o["kind"], {})[f"{ns}/{name}" if ns else name] = o
        self.nodes, self.raw_pods, self.budgets = by.get("Node", {}), by.get("Pod", {}), by.get("PodDisruptionBudget", {})
        if not self.nodes or not self.raw_pods:
            raise DumpError(f"No {'nodes' if not self.nodes else 'pods'} in this dump. Run: {COMMAND}")
        if len(self.nodes) > MAX_NODES or len(self.raw_pods) > MAX_PODS:
            raise DumpError(f"This demo reads up to {MAX_NODES} nodes and {MAX_PODS} pods; the dump has "
                            f"{len(self.nodes)} and {len(self.raw_pods)}.")
        self.capacity = {n: {k: quantity(v) for k, v in o["status"]["allocatable"].items()} for n, o in self.nodes.items()}
        self.pinned = self._pinned(by)
        self.workloads, times = {}, {}
        self.selectors, self.groups, self.group_ids, self.known = {}, [], {}, {}
        self.owner_of = {}
        for key, o in self.raw_pods.items():
            owner, kind = self._owner(o, by.get("ReplicaSet", {}))
            self.owner_of[key] = owner
            if owner:
                w = self.workloads.setdefault(owner, Workload(owner, kind))
                w.replicas += 1
                took = _seconds_to_ready(o["status"])
                if took:
                    times.setdefault(owner, []).append(took)
        for key, w in self.workloads.items():
            source = by.get(w.kind, {}).get(key)
            if source and source["spec"].get("selector"):
                self.selectors[key] = source["spec"]["selector"]
            if source:
                w.replicas = int(source["spec"].get("replicas", 1))
            w.measured = key in times
            w.start = math.ceil(median(times[key])) if key in times else default_start

    @staticmethod
    def _owner(o, replica_sets):
        m = o["metadata"]
        ref = next(iter(m.get("ownerReferences") or []), None)
        if not ref:
            return None, ""
        ns, name, kind = m["namespace"], ref["name"], ref["kind"]
        if kind == "ReplicaSet":
            parent = replica_sets.get(f"{ns}/{name}", {}).get("metadata", {}).get("ownerReferences")
            suffix = "-" + str(m.get("labels", {}).get("pod-template-hash", "\0"))
            if parent:
                name, kind = parent[0]["name"], parent[0]["kind"]
            elif name.endswith(suffix):
                name, kind = name.removesuffix(suffix), "Deployment"
        if not NAME.fullmatch(name):
            raise DumpError(f"'{name[:60]}' is not a Kubernetes name.")
        return f"{ns}/{name}", kind

    @staticmethod
    def _pinned(by):
        """Claims whose volume can only be used on some nodes, with that node rule."""
        volumes = {n: o["spec"].get("nodeAffinity", {}).get("required") for n, o in by.get("PersistentVolume", {}).items()}
        return {k: rule for k, o in by.get("PersistentVolumeClaim", {}).items() if (rule := volumes.get(o["spec"].get("volumeName")))}

    def group(self, pod):
        """A number for pods that look the same to every selector: one namespace, workload and set of labels."""
        key = pod.ns, pod.owner, frozenset(pod.labels.items())
        if key not in self.group_ids:
            look = copy.copy(pod)
            look.group = self.group_ids[key] = len(self.groups)
            self.groups.append(look)
        return self.group_ids[key]

    def matching(self, rule, test):
        """The groups that pass a test, asked once per group. `rule` is part of the site, so its id stays its own."""
        entry = self.known.setdefault(id(rule), [0, []])
        while entry[0] < len(self.groups):
            if test(self.groups[entry[0]]):
                entry[1].append(entry[0])
            entry[0] += 1
        return entry[1]

    def selector(self, owner):
        """The controller's own selector. Pod labels also carry hashes and, in newer clusters, the node's zone."""
        if owner in self.selectors:
            return self.selectors[owner]
        pod = next(o for k, o in self.raw_pods.items() if self.owner_of[k] == owner)
        self.selectors[owner] = {"matchLabels": {k: v for k, v in (pod["metadata"].get("labels") or {}).items()
                                                 if k not in HASHES and not k.startswith(TOPOLOGY)}}
        return self.selectors[owner]

    def ready_node(self, name):
        return any(c.get("status") == "True" for c in self.nodes[name]["status"].get("conditions", []))

    def notes(self):
        """What a person should know about the dump before trusting the rehearsal."""
        out = []
        for n, o in self.nodes.items():
            if not self.ready_node(n):
                out.append(f"{n} is NotReady already. It is left out of the window.")
            elif o["spec"].get("unschedulable"):
                out.append(f"{n} is cordoned already. The runbook uncordons it after its patch.")
        for k, o in self.raw_pods.items():
            phase = o["status"].get("phase")
            if phase == "Pending":
                out.append(f"{k} is Pending already. The rehearsal keeps it Pending.")
        guessed = sorted(k for k, w in self.workloads.items() if w.serves and not w.measured)
        if guessed:
            more = f" and {len(guessed) - 4} more" if len(guessed) > 4 else ""
            out.append(f"No start time in the dump for {', '.join(guessed[:4])}{more}. Two minutes assumed.")
        scratch = sorted({self.owner_of[k] or k for k, o in self.raw_pods.items()
                          if any("emptyDir" in v for v in o["spec"].get("volumes", []))
                          and not (self.owner_of[k] and self.workloads[self.owner_of[k]].kind == "DaemonSet")})
        if scratch:
            out.append(f"{len(scratch)} workloads keep files in emptyDir, which a drain deletes: {', '.join(scratch[:4])}.")
        return out[:12]
