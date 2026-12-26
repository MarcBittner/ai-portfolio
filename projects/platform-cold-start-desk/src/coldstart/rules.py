"""What each workload needs before it can START after a blackout. Each rule names the line it comes from."""
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from .files import N, Platform, Service, Webhook, Workload

PHASES = ["admission", "node", "mount", "init_image", "init", "image"]
CSI_SECRETS = "secrets-store.csi.k8s.io"


@dataclass(frozen=True)
class Need:
    who: str
    on: tuple[str, ...]
    phase: str
    rule: str
    why: str
    line: int
    fix_key: tuple[str, ...] = ()


@dataclass(frozen=True)
class Changes:
    """Fixes not yet written into the files. The search tries hundreds, so it must not edit text each time."""

    exempt: frozenset = field(default_factory=frozenset)
    ignore: frozenset = field(default_factory=frozenset)
    direct: frozenset = field(default_factory=frozenset)
    moved: frozenset = field(default_factory=frozenset)
    boot_secret: frozenset = field(default_factory=frozenset)
    no_wait: frozenset = field(default_factory=frozenset)


NO_CHANGES = Changes()


def once(key):
    """Keeps the answer with the platform: the files do not change while the search tries hundreds of changes."""
    def wrap(f):
        def inner(p: Platform, *args):
            k = (f.__name__, *key(*args))
            if k not in p.memo:
                p.memo[k] = f(p, *args)
            return p.memo[k]
        return inner
    return wrap


def matches(selector: dict | None, labels: dict) -> bool:
    for k, v in ((selector or {}).get("matchLabels") or {}).items():
        if str(labels.get(k)) != str(v):
            return False
    for e in (selector or {}).get("matchExpressions") or []:
        has, value = e.get("key") in labels, str(labels.get(e.get("key")))
        values = [str(x) for x in e.get("values") or []]
        ok = {"In": has and value in values, "NotIn": not has or value not in values, "Exists": has, "DoesNotExist": not has}
        if not ok.get(e.get("operator"), True):
            return False
    return True


@once(lambda hook: (hook.id, hook.node.line))
def sees_new_pods(p: Platform, hook: Webhook) -> bool:
    for r in hook.node.list("rules"):
        v = r.v
        groups, ops, res = (v.get(k) or [] for k in ("apiGroups", "operations", "resources"))
        if {"", "*"} & {g or "" for g in groups} and {"CREATE", "*"} & set(ops) and {"pods", "*", "*/*"} & set(res):
            return v.get("scope") != "Cluster"
    return False


def skips_proxy(host: str, no_proxy: list[str]) -> bool:
    name = host.rsplit(":", 1)[0].lower()
    for raw in no_proxy:
        e = raw.strip().lower().rsplit(":", 1)[0]
        if e == "*" or e.startswith((".", "*.")) and name.endswith(e.lstrip("*")) or e and (name == e or name.endswith("." + e)):
            return True
    return False


def find_service(p: Platform, host: str, ns: str) -> Service | None:
    name = host.rsplit(":", 1)[0].lower().rstrip(".")
    if s := next((s for s in p.services.values() if name in s.hosts), None):
        return s
    parts = re.sub(r"\.svc(\.cluster\.local)?$", "", name).split(".")
    return p.services.get(f"{parts[1]}/{parts[0]}" if len(parts) == 2 else f"{ns}/{name}")


ADDRESS = re.compile(r"(?://|\b(?:nslookup|nc|ping|dig|curl|wget|getent hosts)(?:\s+-\S+)*\s+(?:https?://)?)([A-Za-z0-9.-]+)|([A-Za-z0-9.-]+):\d{2,5}\b")


def _strings(n: N):
    v = n.v
    if isinstance(v, str):
        yield v, n.line
    elif isinstance(v, list):
        for x in n.list():
            yield from _strings(x)
    elif isinstance(v, dict):
        for k in v:
            yield from _strings(n.get(k))


@once(lambda box, ns: (id(box.node), ns))
def called(p: Platform, box: N, ns: str) -> list[tuple[Service, int, bool]]:
    """Services a container names in its command, args or env, with the line, and whether by a DNS name."""
    out = {}
    for key in ("command", "args", "env"):
        n = box.get(key)
        parts = [n] if n and key != "env" else [v for e in box.list("env") if (v := e.get("value"))]
        for text, line in (t for part in parts for t in _strings(part)):
            for m in ADDRESS.finditer(text):
                host = m[1] or m[2]
                s = find_service(p, host, ns)
                if s and s.behind:
                    out.setdefault(s.id, (s, line, not re.fullmatch(r"[\d.]+", host)))
    return list(out.values())


@once(lambda: ())
def asks(p: Platform) -> list[dict]:
    """Calls named in the containers that keep running. The files do not say whether a program can start without the answer."""
    out = []
    for w in p.workloads.values():
        for c in w.containers:
            for s, line, _ in [] if c.holds else called(p, c.node, w.ns):
                out += [{"id": f"{w.id}>{b}", "who": w.id, "on": b, "line": line} for b in s.behind if b != w.id]
    return list({a["id"]: a for a in out}.values())


@once(lambda folder: (folder,))
def _provides(p: Platform, folder: str) -> tuple[str, ...]:
    """DaemonSets that hand something to the kubelet through a folder on the node."""
    found = []
    for w in p.workloads.values():
        paths = [v.text("hostPath", "path").rstrip("/") for v in w.pod.list("volumes")]
        if w.kind == "DaemonSet" and any(x.startswith(folder) for x in paths):
            found.append(w.id)
    return tuple(found)


def needs(p: Platform, ch: Changes = NO_CHANGES, hard: frozenset = frozenset(), boot_host: str = "") -> tuple[list[Need], list[str]]:
    out: list[Need] = []
    outside: set[str] = set()
    network, dns = _provides(p, "/etc/cni/net.d"), p.services.get("kube-system/kube-dns")
    devices = _provides(p, "/var/lib/kubelet/device-plugins")
    proxy = p.node_files[0] if p.node_files else None
    proxy_host = urlsplit(proxy.proxy if "//" in proxy.proxy else "//" + proxy.proxy).hostname or "" if proxy else ""
    proxy_service = find_service(p, proxy_host, "") if proxy else None
    if not network:
        outside.add("The pod network. No DaemonSet here writes /etc/cni/net.d.")
    if proxy and not (proxy_service and proxy_service.behind):
        outside.add(f"The proxy {proxy_host}, which the nodes use to pull images.")

    def add(w: Workload, on, phase, rule, why, line, key=()):
        out.append(Need(w.id, tuple(on), phase, rule, why, line, tuple(key)))

    def by_name(w: Workload, line: int, phase: str, key):
        if dns and dns.behind:
            add(w, dns.behind, phase, "dns", "It looks up a name, so cluster DNS must answer first.", line, key)

    for w in p.workloads.values():
        for h in p.webhooks:
            labels = p.namespaces.get(w.ns, {}) | {"kubernetes.io/metadata.name": w.ns}
            if (h.id in ch.ignore or (h.id, w.ns) in ch.exempt or h.node.text("failurePolicy") == "Ignore" or not sees_new_pods(p, h)
                    or not matches(h.node.map("namespaceSelector"), labels) or not matches(h.node.map("objectSelector"), w.labels)):
                continue
            s = p.services.get(h.service) or find_service(p, urlsplit(h.url).hostname or "", "") if h.service or h.url else None
            if not s or not s.behind:
                outside.add(f"The checker {h.id}, whose pods are not in these files.")
                continue
            fail = h.node.get("failurePolicy")
            add(w, s.behind, "admission", "admission",
                f"The cluster will not create this pod until {h.id} has approved it" + (" (failurePolicy: Fail)." if fail else " (Fail is the default)."),
                (fail or h.node).line, (h.id, w.ns))
        if not w.tolerates_not_ready or not w.host_network:
            if network and w.id not in network:
                add(w, network, "node", "network", "Its node takes no such pod until the pod network runs there.", w.pod.line)
            elif w.id in network:
                add(w, (w.id,), "node", "network", "It brings the pod network, yet it does not tolerate a node without one "
                    "(it needs hostNetwork and a toleration for node.kubernetes.io/not-ready).", w.pod.line)
        for v in w.pod.list("volumes"):
            if v.text("csi", "driver") != CSI_SECRETS:
                continue
            ref = v.text("csi", "volumeAttributes", "secretProviderClass")
            if (w.id, ref) in ch.boot_secret:
                continue
            driver = _provides(p, f"/var/lib/kubelet/plugins/{CSI_SECRETS}") or _provides(p, "/var/lib/kubelet/plugins/csi-secrets-store")
            if driver:
                add(w, driver, "mount", "secret", "The secrets driver on its node must mount this volume.", v.line, (w.id, ref))
            else:
                outside.add("The secrets driver on the nodes.")
            cls = p.providers.get(f"{w.ns}/{ref}")
            address = next((str(x) for k, x in (cls.map("spec", "parameters") if cls else {}).items() if k.lower().endswith("address")), "")
            host = urlsplit(address).hostname or ""
            s = find_service(p, host, w.ns) if host else None
            if s and s.behind:
                add(w, s.behind, "mount", "secret", f"This volume is filled from the secret store at {host}.", v.line, (w.id, ref))
                by_name(w, v.line, "mount", (w.id, ref))
            else:
                outside.add(f"The secret store behind {ref or 'a CSI volume'}.")
        for claim in w.node.list("spec", "volumeClaimTemplates"):
            name = claim.text("spec", "storageClassName")
            driver = _provides(p, "/var/lib/kubelet/plugins/" + p.classes[name].text("provisioner")) if name in p.classes else ()
            if driver:
                add(w, driver, "mount", "storage", f"Its disk comes from the storage driver of class {name}.", claim.line)
            else:
                outside.add(f"The disks of class {name or '(default)'}.")
        for c in w.containers:
            for r in c.node.map("resources", "limits"):
                if "/" in r and devices:
                    add(w, devices, "node", "device", f"It asks for {r}, which a node offers only once the device plugin runs.", c.node.get("resources").line)
                elif "/" in r:
                    outside.add(f"The device plugin that offers {r}.")
            if c.holds and (w.id, c.name) not in ch.no_wait:
                for s, at, named in called(p, c.node, w.ns):
                    add(w, s.behind, "init", "wait", f"Init container {c.name} waits for {s.name}.", at, (w.id, c.name))
                    if named:
                        by_name(w, at, "init", (w.id, c.name))
            if not c.host:
                continue
            if c.preloaded:
                outside.add(f"The image of {c.name} in {w.id}, on each machine from the start (imagePullPolicy: Never).")
                continue
            phase, host, line = "init_image" if c.init else "image", c.host, c.image.line
            comes = "comes from"
            if (w.id, host) in ch.moved:
                host, comes = boot_host, "would now come from"
            s = find_service(p, host, w.ns)
            if s and s.behind:
                add(w, s.behind, phase, "image", f"Its image is pulled from {host}, which these pods serve.", line, (w.id, host))
            else:
                outside.add(f"The registry {host}.")
            if proxy and proxy_service and proxy_service.behind and host not in ch.direct and not skips_proxy(host, proxy.no_proxy):
                add(w, proxy_service.behind, phase, "proxy",
                    f"Its image {comes} {host}, and the nodes reach that only through the proxy {proxy_host}.", line, (host, w.id))
    for a in asks(p):
        if a["id"] in hard:
            add(p.workloads[a["who"]], (a["on"],), "init", "asked", "You marked this call as needed to start.", a["line"])
    return list(dict.fromkeys(out)), sorted(outside)
