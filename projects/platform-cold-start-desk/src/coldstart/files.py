"""Reads Kubernetes manifests with their line numbers, so every finding can name its line and every fix is a small edit."""
import re
from collections.abc import Iterator
from dataclasses import dataclass, field

import yaml

Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
MAX_WORKLOADS = 80
KINDS = {"Deployment", "StatefulSet", "DaemonSet"}


class Refused(Exception):
    pass


class N:
    """One YAML node: plain value, line number, and the node itself for edits."""

    __slots__ = ("_v", "node")

    def __init__(self, node):
        self.node = node

    @property
    def line(self) -> int:
        return self.node.start_mark.line + 1

    @property
    def v(self):
        if not hasattr(self, "_v"):
            self._v = plain(self.node)
        return self._v

    def get(self, *path: str) -> "N | None":
        node = self.node
        for key in path:
            if not isinstance(node, yaml.MappingNode):
                return None
            node = next((v for k, v in node.value if k.value == key), None)
            if node is None:
                return None
        return N(node)

    def val(self, *path: str, default=None):
        n = self.get(*path)
        return default if n is None or n.v is None else n.v

    def text(self, *path: str) -> str:
        v = self.val(*path)
        return "" if v is None or isinstance(v, (dict, list)) else str(v)

    def map(self, *path: str) -> dict:
        v = self.val(*path)
        return v if isinstance(v, dict) else {}

    def list(self, *path: str) -> list["N"]:
        n = self.get(*path)
        return [N(x) for x in n.node.value] if n and isinstance(n.node, yaml.SequenceNode) else []


def plain(node):
    if isinstance(node, yaml.MappingNode):
        return {str(k.value): plain(v) for k, v in node.value}
    if isinstance(node, yaml.SequenceNode):
        return [plain(x) for x in node.value]
    if node.tag == "tag:yaml.org,2002:null":
        return None
    if node.tag == "tag:yaml.org,2002:bool":
        return node.value.lower() in ("true", "yes", "on")
    if node.tag == "tag:yaml.org,2002:int" and re.fullmatch(r"-?\d{1,18}", node.value):
        return int(node.value)
    return node.value


@dataclass
class Container:
    node: N
    name: str
    image: N | None
    init: bool

    @property
    def holds(self) -> bool:
        """An init container has to end before the pod goes on. A sidecar (restartPolicy: Always) only has to run."""
        return self.init and self.node.text("restartPolicy") != "Always"

    @property
    def preloaded(self) -> bool:
        return self.node.text("imagePullPolicy") == "Never"

    @property
    def host(self) -> str:
        return image_host(self.image.v) if self.image and isinstance(self.image.v, str) else ""


@dataclass
class Workload:
    id: str
    ns: str
    name: str
    kind: str
    node: N
    labels: dict
    pod: N
    containers: list[Container]
    host_network: bool
    tolerates_not_ready: bool


@dataclass
class Service:
    ns: str
    name: str
    node: N
    behind: tuple[str, ...]
    hosts: tuple[str, ...]

    @property
    def id(self) -> str:
        return f"{self.ns}/{self.name}"


@dataclass
class Webhook:
    id: str
    node: N
    mutating: bool
    service: str
    url: str


@dataclass
class NodeFile:
    node: N
    proxy: str
    no_proxy: list[str]


@dataclass
class Platform:
    text: str
    workloads: dict[str, Workload] = field(default_factory=dict)
    services: dict[str, Service] = field(default_factory=dict)
    webhooks: list[Webhook] = field(default_factory=list)
    namespaces: dict[str, dict] = field(default_factory=dict)
    providers: dict[str, N] = field(default_factory=dict)
    classes: dict[str, N] = field(default_factory=dict)
    node_files: list[NodeFile] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    memo: dict = field(default_factory=dict)


def image_host(image: str) -> str:
    first, slash, _ = image.partition("/")
    return first if slash and ("." in first or ":" in first or first == "localhost") else "docker.io"


def _check(text: str) -> None:
    depth = 0
    for count, e in enumerate(yaml.parse(text, Loader=Loader)):
        if isinstance(e, yaml.AliasEvent):
            raise Refused(f"Line {e.start_mark.line + 1} uses a YAML alias (*name). Write the value out, then try again.")
        if isinstance(e, yaml.CollectionStartEvent):
            depth += 1
        elif isinstance(e, yaml.CollectionEndEvent):
            depth -= 1
        if depth > 40 or count > 80_000:
            raise Refused("These files are larger or deeper nested than this demo reads.")


def _hint(text: str) -> str:
    return " Render the Helm templates first (helm template)." if "{{" in text else ""


def _objects(text: str) -> Iterator[N]:
    try:
        _check(text)
        docs = [N(d) for d in yaml.compose_all(text, Loader=Loader) if isinstance(d, yaml.MappingNode)]
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        where = f" at line {mark.line + 1}" if mark else ""
        raise Refused(f"This is not valid YAML{where}: {getattr(e, 'problem', None) or 'it cannot be read'}.{_hint(text)}") from None
    for d in docs:
        if d.text("kind").endswith("List") and d.list("items"):
            yield from d.list("items")
        else:
            yield d


def _meta(o: N) -> tuple[str, str]:
    return o.text("metadata", "namespace") or "default", o.text("metadata", "name")


def _tolerates(pod: N) -> bool:
    for t in pod.list("tolerations"):
        key, effect = t.text("key"), t.text("effect")
        if (not key and t.text("operator") == "Exists" or key == "node.kubernetes.io/not-ready") and effect in ("", "NoSchedule"):
            return True
    return False


def _workload(o: N) -> Workload:
    ns, name = _meta(o)
    pod = o.get("spec", "template", "spec")
    if not name or pod is None or not pod.list("containers"):
        raise Refused(f"Line {o.line}: this {o.text('kind')} has no name or no spec.template.spec.containers.")
    boxes = [Container(c, c.text("name"), c.get("image"), init) for init in (True, False)
             for c in pod.list("initContainers" if init else "containers")]
    return Workload(f"{ns}/{name}", ns, name, o.text("kind"), o, o.map("spec", "template", "metadata", "labels"), pod, boxes,
                    pod.val("hostNetwork") is True, _tolerates(pod))


def _node_files(o: N) -> Iterator[NodeFile]:
    stack = [o]
    while stack:
        n = stack.pop()
        if isinstance(n.node, yaml.MappingNode):
            content = n.get("content")
            if n.text("path").endswith(".conf") and content and isinstance(content.v, str):
                proxy = re.search(r"HTTPS_PROXY=([^\"'\s]+)", content.v, re.IGNORECASE)
                skip = re.search(r"NO_PROXY=([^\"'\s]*)", content.v, re.IGNORECASE)
                if proxy:
                    yield NodeFile(content, proxy[1], [x for x in (skip[1] if skip else "").split(",") if x])
            stack += [N(v) for _, v in n.node.value]
        elif isinstance(n.node, yaml.SequenceNode):
            stack += [N(v) for v in n.node.value]


def read(text: str) -> Platform:
    p, services = Platform(text), []
    for o in _objects(text):
        kind, (ns, name) = o.text("kind"), _meta(o)
        if kind in KINDS:
            w = _workload(o)
            if o.val("spec", "replicas") == 0:
                p.notes.append(f"{w.id} is set to 0 replicas and is left out.")
                continue
            if w.id in p.workloads:
                raise Refused(f"Line {o.line}: {w.id} is in these files twice.")
            p.workloads[w.id] = w
        elif kind == "Service":
            services.append((ns, name, o))
        elif kind == "Namespace":
            p.namespaces[name] = o.map("metadata", "labels")
        elif kind in ("ValidatingWebhookConfiguration", "MutatingWebhookConfiguration"):
            for h in o.list("webhooks"):
                s = h.get("clientConfig", "service")
                p.webhooks.append(Webhook(h.text("name") or name, h, kind[0] == "M", f"{s.text('namespace')}/{s.text('name')}" if s else "",
                                          h.text("clientConfig", "url")))
                if h.list("matchConditions"):
                    p.notes.append(f"{h.text('name')} has matchConditions, which are not read here. It is taken to see every pod it matches.")
        elif kind == "SecretProviderClass":
            p.providers[f"{ns}/{name}"] = o
        elif kind == "StorageClass":
            p.classes[name] = o
        elif kind in ("Pod", "ReplicaSet", "Job", "CronJob"):
            p.notes.append(f"Line {o.line}: {kind} {ns}/{name} is not read. " + (
                "A bare pod is not made again when its node is gone." if kind == "Pod" else "Only Deployments, StatefulSets and DaemonSets are."))
        elif kind.startswith("Kubeadm") or kind == "NodeConfig":
            p.node_files += _node_files(o)
    if not p.workloads:
        raise Refused("There is no Deployment, StatefulSet or DaemonSet in these files." + _hint(text))
    if len(p.workloads) > MAX_WORKLOADS:
        raise Refused(f"This demo reads up to {MAX_WORKLOADS} workloads. These files have {len(p.workloads)}.")
    for ns, name, o in services:
        pick = o.map("spec", "selector")
        behind = tuple(w.id for w in p.workloads.values() if pick and w.ns == ns and pick.items() <= w.labels.items())
        named = o.map("metadata", "annotations").get("external-dns.alpha.kubernetes.io/hostname") or ""
        ips = [o.text("spec", "clusterIP"), o.text("spec", "loadBalancerIP")]
        hosts = [h.strip().rstrip(".") for h in str(named).split(",")] + [i for i in ips if i and i != "None"]
        p.services[f"{ns}/{name}"] = Service(ns, name, o, behind, tuple(h for h in hosts if h))
    if len({f.proxy for f in p.node_files}) > 1:
        p.notes.append("The nodes use more than one proxy. Only the first one is followed.")
    return p
