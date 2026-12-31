"""Reads Kubernetes manifests: which service needs which image, secret, store and other service."""

import re
from dataclasses import dataclass, field
from typing import Any

import yaml

from .errors import ReadError

FILE = "manifests.yaml"
MOST_WORKLOADS = 60
WORKLOADS = {"Deployment", "StatefulSet", "DaemonSet", "CronJob", "Job"}
ECR = re.compile(r"^(\d{12}|\$\{\w+\})\.dkr\.ecr\.([\w-]+|\$\{\w+\})\.amazonaws\.com/([^:@]+)")


class _Loader(yaml.SafeLoader):
    """Without aliases a small file cannot unfold into a huge one."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            mark = self.peek_event().start_mark
            raise yaml.composer.ComposerError(None, None, "YAML aliases (*name) are not read here", mark)
        return super().compose_node(parent, index)


def load_all(text: str, file: str) -> list[tuple[int, Any]]:
    """Each document with the line it starts on."""
    loader = None
    try:
        loader = _Loader(text)
        documents = []
        while loader.check_node():
            node = loader.get_node()
            documents.append((node.start_mark.line + 1, loader.construct_document(node)))
        return documents
    except yaml.MarkedYAMLError as error:
        line = error.problem_mark.line + 1 if error.problem_mark else None
        raise ReadError(file, error.problem or "this is not YAML", line) from error
    except (yaml.YAMLError, ValueError, TypeError, RecursionError) as error:
        raise ReadError(file, "this is not YAML the reader can parse") from error
    finally:
        if loader:
            loader.dispose()


@dataclass
class Workload:
    name: str
    kind: str
    namespace: str
    line: int
    images: list[str] = field(default_factory=list)
    values: list[tuple[str, str]] = field(default_factory=list)
    hidden_values: list[tuple[str, str]] = field(default_factory=list)
    secrets: set[str] = field(default_factory=set)
    unknown_secrets: set[str] = field(default_factory=set)
    missing_configs: list[str] = field(default_factory=list)
    secret_settings: list[str] = field(default_factory=list)  # secrets read whole, so their keys are not known
    unknown_calls: list[str] = field(default_factory=list)
    volumes: list[str] = field(default_factory=list)
    hosts: set[str] = field(default_factory=set)
    calls: set[str] = field(default_factory=set)
    objects: set[str] = field(default_factory=set)

    @property
    def repositories(self) -> set[str]:
        return {match.group(3) for image in self.images if (match := ECR.match(image))}


@dataclass
class Cluster:
    text: str
    workloads: dict[str, Workload] = field(default_factory=dict)
    strings: dict[str, list[str]] = field(default_factory=dict)
    lines: dict[str, int] = field(default_factory=dict)


def _get(value: Any, *path: str) -> Any:
    for step in path:
        value = value.get(step) if isinstance(value, dict) else None
    return value


def _list(value: Any) -> list[dict]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _strings(value: Any) -> list[str]:
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in _strings(v)]
    return [value] if isinstance(value, str) else []


def read(text: str) -> Cluster:
    cluster = Cluster(text)
    objects: dict[tuple[str, str, str], dict] = {}
    for line, document in load_all(text, FILE):
        if document is None:
            continue
        name, kind = _get(document, "metadata", "name"), _get(document, "kind")
        if not isinstance(name, str) or not isinstance(kind, str):
            raise ReadError(FILE, "each document needs a kind and a metadata.name", line)
        space = _get(document, "metadata", "namespace")
        space = space if isinstance(space, str) else "default"
        if (kind, space, name) in objects:
            raise ReadError(FILE, f"{kind} {name} is in the file twice", line)
        objects[kind, space, name] = document
        key = f"{kind}/{name}"
        cluster.strings[key] = cluster.strings.get(key, []) + _strings(document)
        cluster.lines.setdefault(key, line)
        if kind in WORKLOADS:
            if name in cluster.workloads:
                raise ReadError(FILE, f"two workloads are called {name}", line)
            cluster.workloads[name] = Workload(name, kind, space, line)
    if not cluster.workloads:
        raise ReadError(FILE, "no Deployment, StatefulSet, DaemonSet, Job or CronJob found")
    if len(cluster.workloads) > MOST_WORKLOADS:
        raise ReadError(FILE, f"{len(cluster.workloads)} workloads. This page reads at most {MOST_WORKLOADS}")
    for work in cluster.workloads.values():
        _fill(work, objects)
    services = _services(cluster, objects)
    for work in cluster.workloads.values():
        work.calls = _calls(work, services)
    _hosts(cluster, objects, services)
    return cluster


def _fill(work: Workload, objects: dict) -> None:
    space = work.namespace
    document = objects[work.kind, space, work.name]
    work.objects.add(f"{work.kind}/{work.name}")
    spec = _get(document, "spec") or {}
    if work.kind == "CronJob":
        spec = _get(spec, "jobTemplate", "spec") or {}
    pod = _get(spec, "template", "spec") or {}
    for claim in _list(_get(spec, "volumeClaimTemplates")):
        work.volumes.append(str(_get(claim, "metadata", "name")))
    mounted: list[str] = []
    for volume in _list(_get(pod, "volumes")):
        if _get(volume, "persistentVolumeClaim"):
            work.volumes.append(str(_get(volume, "name")))
        if _get(volume, "secret", "secretName"):
            mounted.append(_get(volume, "secret", "secretName"))
    used = list(mounted)
    for container in _list(_get(pod, "initContainers")) + _list(_get(pod, "containers")):
        if isinstance(container.get("image"), str):
            work.images.append(container["image"])
        for source in _list(container.get("envFrom")):
            if _get(source, "secretRef", "name"):
                used.append(source["secretRef"]["name"])
                work.secret_settings.append(str(source["secretRef"]["name"]))
            config = _get(source, "configMapRef", "name")
            data = _get(objects.get(("ConfigMap", space, config), {}), "data")
            if config and ("ConfigMap", space, config) not in objects:
                work.missing_configs.append(str(config))
            if config:
                work.objects.add(f"ConfigMap/{config}")
            work.values += [(str(k), str(v)) for k, v in (data if isinstance(data, dict) else {}).items()]
        for item in _list(container.get("env")):
            key = str(item.get("name"))
            if "value" in item:
                work.values.append((key, str(item["value"])))
            reference = _get(item, "valueFrom", "configMapKeyRef")
            if reference:
                data = _get(objects.get(("ConfigMap", space, _get(reference, "name")), {}), "data")
                work.objects.add(f"ConfigMap/{_get(reference, 'name')}")
                work.values.append((key, str(_get(data, str(_get(reference, "key"))) or "")))
            secret = _get(item, "valueFrom", "secretKeyRef", "name")
            if secret:
                used.append(secret)
                work.hidden_values.append((key, secret))
    for secret in used:
        _follow_secret(work, str(secret), objects)


def _follow_secret(work: Workload, secret: str, objects: dict) -> None:
    for (kind, space, name), document in objects.items():
        if kind != "ExternalSecret" or space != work.namespace:
            continue
        if (_get(document, "spec", "target", "name") or name) != secret:
            continue
        keys = [_get(i, "extract", "key") for i in _list(_get(document, "spec", "dataFrom"))]
        keys += [_get(i, "remoteRef", "key") for i in _list(_get(document, "spec", "data"))]
        found = {k for k in keys if isinstance(k, str)}
        if found:
            work.secrets |= found
            store = _get(document, "spec", "secretStoreRef") or {}
            work.objects |= {f"ExternalSecret/{name}", f"{store.get('kind', 'SecretStore')}/{store.get('name')}"}
            return
    work.unknown_secrets.add(secret)


def _services(cluster: Cluster, objects: dict) -> dict[tuple[str, str], str]:
    """(namespace, service name) to the workload whose pods it selects."""
    found: dict[tuple[str, str], str] = {}
    for (kind, space, name), document in objects.items():
        selector = _get(document, "spec", "selector")
        if kind != "Service" or not isinstance(selector, dict) or not selector:
            continue
        for work in cluster.workloads.values():
            labels = _get(objects[work.kind, work.namespace, work.name], "spec", "template", "metadata", "labels")
            if work.namespace == space and isinstance(labels, dict) and selector.items() <= labels.items():
                found[space, name] = work.name
    return found


def _calls(work: Workload, services: dict[tuple[str, str], str]) -> set[str]:
    found = set()
    for _, value in work.values:
        for host in re.findall(r"[a-z0-9][a-z0-9.-]*", value.lower()):
            name, _, rest = host.partition(".")
            space = rest.split(".")[0] if rest else work.namespace
            target = services.get((space, name))
            if target and target != work.name:
                found.add(target)
            inside = re.fullmatch(r"[a-z0-9-]+\.[a-z0-9-]+\.svc(\.cluster\.local)?\.?", host)
            if inside and not target and host not in work.unknown_calls and not host.startswith("kubernetes.default."):
                work.unknown_calls.append(host)
    return found


def _hosts(cluster: Cluster, objects: dict, services: dict[tuple[str, str], str]) -> None:
    for (kind, space, _), document in objects.items():
        if kind != "Ingress":
            continue
        for rule in _list(_get(document, "spec", "rules")):
            for path in _list(_get(rule, "http", "paths")):
                target = services.get((space, _get(path, "backend", "service", "name")))
                if target:
                    cluster.workloads[target].hosts.add(str(rule.get("host") or "*"))
