"""Read pasted manifests and site profiles, or say what is wrong with them."""
import re

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

MAX_TEXT = 300_000
MAX_DOCS = 200
MAX_SITES = 40
POD_AT = {
    "Pod": ("spec",),
    "Deployment": ("spec", "template", "spec"),
    "StatefulSet": ("spec", "template", "spec"),
    "DaemonSet": ("spec", "template", "spec"),
    "Job": ("spec", "template", "spec"),
    "CronJob": ("spec", "jobTemplate", "spec", "template", "spec"),
}


class BadInput(ValueError):
    pass


class _Loader(yaml.SafeLoader):
    """Safe YAML without aliases: a few lines of nested aliases can grow to gigabytes."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise BadInput(f"Line {self.peek_event().start_mark.line + 1}: YAML aliases (*name) are not read here.")
        return super().compose_node(parent, index)


# Timestamps stay text, so that a patch can be written back as JSON.
_Loader.yaml_implicit_resolvers = {
    k: [(tag, rx) for tag, rx in v if tag != "tag:yaml.org,2002:timestamp"]
    for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def _yaml(text: str, what: str) -> list:
    if len(text) > MAX_TEXT:
        raise BadInput(f"The {what} text is over {MAX_TEXT // 1000} KB.")
    try:
        return [d for d in yaml.load_all(text, _Loader) if d is not None]  # noqa: S506 (a SafeLoader)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f"Line {mark.line + 1}: " if mark else ""
        raise BadInput(f"{where}the {what} text is not valid YAML: {getattr(exc, 'problem', None) or exc}.") from None
    except (RecursionError, ValueError, TypeError) as exc:
        if isinstance(exc, BadInput):
            raise
        raise BadInput(f"The {what} text cannot be read as YAML.") from None


def _need(ok: bool, name: str, says: str) -> None:
    if not ok:
        raise BadInput(f"{name}: {says}.")


def _present(node):
    """Without the keys that have no value: Kubernetes reads those as absent, and Helm writes many of them."""
    if isinstance(node, dict):
        return {k: _present(v) for k, v in node.items() if v is not None}
    return [_present(v) for v in node] if isinstance(node, list) else node


def pod_spec(doc: dict) -> dict | None:
    at = POD_AT.get(doc.get("kind", ""))
    if not at:
        return None
    for key in at:
        doc = doc.get(key) if isinstance(doc, dict) else None
    return doc


def check_shape(doc: dict) -> None:
    """The parts the checks read have the types Kubernetes gives them."""
    name = f"{doc.get('kind')}/{doc['metadata']['name']}"
    _need(isinstance(doc.get("spec", {}), dict), name, "spec must be a map")
    _need("spec" in doc or doc["kind"] not in ("StatefulSet", "PersistentVolumeClaim", "Ingress", "Service"), name,
          "spec is missing")
    notes = doc["metadata"].get("annotations", {})
    _need(isinstance(notes, dict) and all(isinstance(v, str) for v in notes.values()), name,
          "annotations must be a map of texts")
    if doc["kind"] in POD_AT:
        pod = pod_spec(doc)
        _need(isinstance(pod, dict), name, "the pod template is missing")
        _need(isinstance(pod.get("containers"), list) and pod["containers"], name, "containers must be a list")
        outer = doc
        for key in POD_AT[doc["kind"]][:-1]:
            outer = outer[key]
        about = outer.get("metadata", {})
        _need(isinstance(about, dict) and isinstance(about.get("labels", {}), dict), name,
              "the metadata and labels of the pod template must be maps")
        for key in ("nodeSelector", "securityContext"):
            _need(isinstance(pod.get(key, {}), dict), name, f"{key} must be a map")
        for key in ("containers", "initContainers", "volumes"):
            items = pod.get(key, [])
            _need(isinstance(items, list) and all(isinstance(c, dict) and isinstance(c.get("name"), str) for c in items),
                  name, f"each entry of {key} needs a name")
        for c in pod["containers"] + pod.get("initContainers", []):
            at = f"{name} {c['name']}"
            _need(isinstance(c.get("image"), str) and c["image"], at, "image is missing")
            _need(isinstance(c.get("securityContext", {}), dict), at, "securityContext must be a map")
            caps = c.get("securityContext", {}).get("capabilities", {})
            _need(isinstance(caps, dict) and all(isinstance(caps.get(k, []), list) for k in ("add", "drop")), at,
                  "capabilities must hold lists")
            for key in ("env", "volumeMounts"):
                items = c.get(key, [])
                _need(isinstance(items, list) and all(isinstance(e, dict) and isinstance(e.get("name"), str)
                                                      for e in items), at, f"each entry of {key} needs a name")
        for v in pod.get("volumes", []):
            claim = v.get("persistentVolumeClaim", {})
            _need(isinstance(claim, dict), name, "persistentVolumeClaim must be a map")
        outer = doc["spec"].get("replicas", 1)
        _need(isinstance(outer, int), name, "replicas must be a number")
    claims = doc["spec"].get("volumeClaimTemplates", []) if doc["kind"] == "StatefulSet" else (
        [doc] if doc["kind"] == "PersistentVolumeClaim" else [])
    _need(isinstance(claims, list), name, "volumeClaimTemplates must be a list")
    for c in claims:
        ok = isinstance(c, dict) and isinstance(c.get("spec"), dict) and isinstance(c.get("metadata"), dict)
        _need(ok and isinstance(c["metadata"].get("name"), str), name, "each claim needs metadata.name and spec")
        modes = c["spec"].get("accessModes", [])
        _need(isinstance(modes, list) and all(isinstance(m, str) for m in modes), name, "accessModes must be a list of texts")
    if doc["kind"] == "Ingress":
        rules = doc["spec"].get("rules", [])
        _need(isinstance(rules, list) and all(isinstance(r, dict) and isinstance(r.get("http", {}), dict) for r in rules),
              name, "rules must be a list of maps")
    if doc["kind"] == "Service":
        ports = doc["spec"].get("ports", [])
        _need(isinstance(ports, list) and all(isinstance(p, dict) for p in ports), name, "ports must be a list")


def load_release(text: str) -> list[dict]:
    docs = [_present(d) for d in _yaml(text, "release")]
    if not docs:
        raise BadInput("The release is empty. Paste rendered Kubernetes manifests.")
    if len(docs) > MAX_DOCS:
        raise BadInput(f"The release has more than {MAX_DOCS} resources.")
    seen = set()
    for n, d in enumerate(docs, 1):
        meta = d.get("metadata") if isinstance(d, dict) else None
        if not (isinstance(meta, dict) and all(isinstance(x, str) and x for x in (
                d.get("kind"), d.get("apiVersion"), meta.get("name")))):
            raise BadInput(f"Resource {n} needs apiVersion, kind and metadata.name.")
        # Overlays address a resource by kind and name, so two of the same would be patched together.
        if (d["kind"], meta["name"]) in seen:
            raise BadInput(f"{d['kind']}/{meta['name']} appears twice.")
        seen.add((d["kind"], meta["name"]))
        check_shape(d)
    return docs


class Identity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str = Field("none", pattern="^(eks|azure|gke|none)$")
    ref: str = Field("", max_length=200)


class Site(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=60)
    value: float = Field(0, ge=0, le=1e9, allow_inf_nan=False)
    platform: str = Field("", max_length=40)
    kubernetes: str
    registries: list[str] = []
    mirror: str = ""
    storage: dict[str, list[str]] = {}
    ingress: list[str] = []
    load_balancer: bool = False
    crds: list[str] = []
    pod_security: str = Field("baseline", pattern="^(privileged|baseline|restricted)$")
    egress: list[str] = []
    replace_hosts: dict[str, str] = {}
    object_store: str = ""
    regions: list[str] = []
    identity: Identity = Identity()
    node_labels: dict[str, list[str]] = {}

    @field_validator("kubernetes", mode="before")
    @classmethod
    def version(cls, v):
        if not isinstance(v, str) or not re.fullmatch(r"1\.\d{1,2}", v):
            raise ValueError('must be text in quotes like "1.30"')
        return v

    @property
    def minor(self) -> int:
        return int(self.kubernetes.split(".")[1])


def load_sites(text: str) -> list[Site]:
    docs = _yaml(text, "sites")
    items = docs[0] if len(docs) == 1 else docs
    if not isinstance(items, list) or not items:
        raise BadInput("The sites text must be a list. Each entry starts with - name:")
    if len(items) > MAX_SITES:
        raise BadInput(f"More than {MAX_SITES} sites.")
    out, seen = [], set()
    for n, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise BadInput(f"Site {n} is not a map of settings.")
        try:
            site = Site(**{str(k): v for k, v in item.items()})
        except ValidationError as exc:
            e = exc.errors()[0]
            what = "is not a known setting" if e["type"] == "extra_forbidden" else e["msg"].removeprefix("Value error, ")
            raise BadInput(f"Site {n} ({str(item.get('name', 'no name'))[:60]}): "
                           f"{'.'.join(map(str, e['loc']))} {what}.") from None
        if site.name in seen:
            raise BadInput(f"Site {site.name} appears twice.")
        seen.add(site.name)
        out.append(site)
    return out
