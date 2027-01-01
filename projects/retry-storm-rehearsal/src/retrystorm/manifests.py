"""Reads the call chain out of Kubernetes and Istio manifests, and writes the patches back."""

import copy
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .model import Client, Hop, Pool, System

MAX_BYTES = 64 * 1024
MAX_HOPS = 5
MAX_TRIES = 11
SEPARATOR = re.compile(r"^---[ \t]*(?:#.*)?$", re.MULTILINE)
DEFAULT_BACKLOG = 2048
# The kernel's own ceiling on a listen backlog, net.core.somaxconn, since Linux 5.4.
SOMAXCONN = 4096
DEFAULT_RETRY_ON = "connect-failure,refused-stream,unavailable,cancelled"


class ManifestError(ValueError):
    pass


@dataclass(frozen=True)
class Facts:
    """What no manifest holds."""

    rate: float = 280
    service_ms: float = 80
    client_tries: int = 3
    client_timeout_s: float = 30
    client_backoff_s: float = 0.5
    good_within_s: float = 5
    slots_per_pod: int | None = None


@dataclass
class Layer:
    """One line of the chain table, with the place each number was read from."""

    name: str
    source: str
    tries: int
    per_try: float | None
    timeout: float | None
    retries_on: str


@dataclass
class Reading:
    system: System
    layers: list[Layer]
    pool_name: str
    callers: int
    caller_name: str
    max_pods: int | None
    ready_s: float
    edge_route: tuple[str, str] | None
    hop_routes: list[tuple[str, str] | None]
    notes: list[str] = field(default_factory=list)


class _Loader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.events.AliasEvent):
            raise ManifestError("YAML anchors and aliases are not read here. Write the values out.")
        return super().compose_node(parent, index)


def sample() -> str:
    return (Path(__file__).parent / "sample.yaml").read_text()


def _chunks(text: str) -> list[str]:
    if len(text.encode("utf-8", "replace")) > MAX_BYTES:
        raise ManifestError("The manifests are larger than 64 KB. Paste only the services in the chain.")
    return SEPARATOR.split(text)


def _load(text: str) -> list[tuple[int, dict]]:
    """(chunk, object) for each object, with the items of a List taken out."""
    found = []
    line = 0
    for i, chunk in enumerate(_chunks(text)):
        try:
            doc = yaml.load(chunk, Loader=_Loader)
        except ManifestError:
            raise
        except yaml.YAMLError as e:
            mark = getattr(e, "problem_mark", None)
            where = f"line {line + mark.line + 1}" if mark else f"document {i + 1}, unknown line"
            raise ManifestError(f"This is not valid YAML, {where}: {getattr(e, 'problem', None) or 'bad text'}.") from e
        except (ValueError, RecursionError) as e:
            raise ManifestError(f"Document {i + 1} cannot be read as YAML, unknown line.") from e
        line += chunk.count("\n")
        if isinstance(doc, dict):
            items = doc.get("items") if doc.get("kind") == "List" else [doc]
            found += [(i, o) for o in items or [] if isinstance(o, dict)]
    return found


def _get(obj, *path, default=None):
    for p in path:
        if isinstance(obj, dict):
            obj = obj.get(p)
        elif isinstance(obj, list) and isinstance(p, int) and p < len(obj):
            obj = obj[p]
        else:
            return default
    return default if obj is None else obj


def _list(value) -> list:
    return value if isinstance(value, list) else []


def _name(obj) -> str:
    return str(_get(obj, "metadata", "name", default="unnamed"))


def _short(host) -> str:
    host = str(host)
    return host.split(".")[0] if ".svc" in host or host.count(".") == 1 and not host.endswith(".com") else host


def _seconds(value, where: str) -> float | None:
    if value is None:
        return None
    parts = re.findall(r"(\d+(?:\.\d+)?)(ms|s|m|h)", str(value))
    if not parts or "".join(a + b for a, b in parts) != str(value):
        raise ManifestError(f"{where}: '{str(value)[:40]}' is not a duration such as 3s or 500ms.")
    total = sum(float(n) * {"ms": 0.001, "s": 1, "m": 60, "h": 3600}[u] for n, u in parts)
    return total or None


def _whole(value, where: str, low: int, high: int) -> int:
    try:
        n = int(str(value))
    except ValueError:
        raise ManifestError(f"{where} must be a whole number, not '{str(value)[:40]}'.") from None
    if not low <= n <= high:
        raise ManifestError(f"{where} is {n}. This tool reads {low} to {high}.")
    return n


def _route(vs, destination: str | None):
    for r in _list(_get(vs, "spec", "http")):
        for d in _list(_get(r, "route")):
            if destination is None or _short(_get(d, "destination", "host", default="")) == destination:
                return r
    return None


def _hop(name: str, vs, route) -> tuple[Hop, Layer]:
    where = f"VirtualService {_name(vs)}" if vs else "no VirtualService"
    retries = _get(route, "retries")
    timeout = _seconds(_get(route, "timeout"), f"{where}, timeout")
    if retries is None:
        attempts, per_try, tokens, source = 2, None, DEFAULT_RETRY_ON, f"{where}, mesh default for retries"
    else:
        attempts = _whole(_get(retries, "attempts", default=0), f"{where}, retries.attempts", 0, MAX_TRIES - 1)
        per_try = _seconds(_get(retries, "perTryTimeout"), f"{where}, perTryTimeout")
        tokens, source = str(_get(retries, "retryOn", default=DEFAULT_RETRY_ON)), where
    on = {t.strip() for t in tokens.split(",")}
    gateway = bool(on & {"5xx", "gateway-error"})
    hop = Hop(
        name,
        tries=attempts + 1,
        per_try=per_try,
        timeout=timeout,
        retry_timeout=gateway or "reset" in on,
        retry_status=gateway or bool(on & {"503", "504"}),
        retry_reset=gateway or "reset" in on,
        backoff=_seconds(_get(retries, "backoff"), f"{where}, backoff") or 0.025,
    )
    return hop, Layer(name, source, hop.tries, per_try, timeout, tokens if attempts else "")


def _slots(deploy, facts: Facts) -> tuple[int, int]:
    """Requests one pod works on at once, and how many may wait in its listen backlog."""
    name = _name(deploy)
    for c in _list(_get(deploy, "spec", "template", "spec", "containers")):
        words = []
        for part in [*_list(_get(c, "command")), *_list(_get(c, "args"))]:
            try:
                words += shlex.split(str(part))
            except ValueError:
                words.append(str(part))
        if not any(w.rsplit("/", 1)[-1] == "gunicorn" for w in words):
            continue
        for e in _list(_get(c, "env")):
            if _get(e, "name") == "GUNICORN_CMD_ARGS":
                words += str(_get(e, "value", default="")).split()
        given = {}
        for i, w in enumerate(words):
            m = re.match(r"^(--workers|-w|--threads|--backlog|--worker-class|-k)(?:=(.*))?$", w)
            if m:
                value = m[2] if m[2] is not None else (words[i + 1] if i + 1 < len(words) else "")
                given[{"-w": "--workers", "-k": "--worker-class"}.get(m[1], m[1])] = value
        backlog = _whole(given.get("--backlog", DEFAULT_BACKLOG), f"{name}: gunicorn backlog", 1, 1_000_000)
        backlog = min(backlog, SOMAXCONN)
        if facts.slots_per_pod:
            return facts.slots_per_pod, backlog
        if given.get("--worker-class", "sync") not in ("sync", "gthread"):
            break
        workers = _whole(given.get("--workers", 1), f"{name}: gunicorn workers", 1, 1000)
        return workers * _whole(given.get("--threads", 1), f"{name}: gunicorn threads", 1, 1000), backlog
    if facts.slots_per_pod:
        return facts.slots_per_pod, DEFAULT_BACKLOG
    raise ManifestError(
        f"{name}: no gunicorn workers and threads found. Fill in 'One pod handles at once', "
        "the number of requests a pod works on at the same time."
    )


def parse(text: str, facts: Facts) -> Reading:
    objects = [o for _, o in _load(text)]
    kinds: dict[str, list[dict]] = {}
    for o in objects:
        kinds.setdefault(str(o.get("kind")), []).append(o)
    deploys = {_name(d): d for d in kinds.get("Deployment", [])}
    if not deploys:
        raise ManifestError("No Deployment found. Paste the manifests of the service that fails and of its callers.")
    notes: list[str] = []

    services = {name: name for name in deploys}
    for s in kinds.get("Service", []):
        want = _get(s, "spec", "selector")
        for name, d in deploys.items():
            labels = _get(d, "spec", "template", "metadata", "labels", default={})
            if isinstance(want, dict) and want and isinstance(labels, dict) and want.items() <= labels.items():
                services[_name(s)] = name
                break

    calls: dict[str, list[str]] = {}
    for name, d in deploys.items():
        calls[name] = []
        for c in _list(_get(d, "spec", "template", "spec", "containers")):
            for e in _list(_get(c, "env")):
                for host in re.findall(r"(?:^|//|@)([A-Za-z0-9.-]+)", str(_get(e, "value", default=""))):
                    host = _short(host)
                    target = services.get(host)
                    if target and target != name and host not in calls[name]:
                        calls[name].append(host)

    edge, entry = None, None
    routes = kinds.get("VirtualService", [])
    for vs in routes:
        if any(g != "mesh" for g in _list(_get(vs, "spec", "gateways"))):
            for r in _list(_get(vs, "spec", "http")):
                for d in _list(_get(r, "route")):
                    host = _short(_get(d, "destination", "host", default=""))
                    if host in services and edge is None:
                        edge, entry = vs, host
    if entry is None:
        called = {services[h] for hosts in calls.values() for h in hosts}
        entry = next((n for n in deploys if n not in called), next(iter(deploys)))

    path = [entry]
    while calls[services[path[-1]]]:
        options = [h for h in calls[services[path[-1]]] if services[h] not in {services[p] for p in path}]
        if not options:
            break
        if len(options) > 1:
            notes.append(f"{services[path[-1]]} calls {', '.join(options)}. Only the path to {options[0]} is followed.")
        path.append(options[0])
    if len(path) > MAX_HOPS:
        raise ManifestError(f"The chain has {len(path)} services. This tool reads up to {MAX_HOPS}.")
    for name in deploys:
        if name not in {services[p] for p in path}:
            notes.append(f"Deployment {name} is not in the chain and is left out.")

    hops, layers, hop_routes = [], [], []
    for i, host in enumerate(path):
        vs = edge if i == 0 and edge else None
        if vs is None:
            vs = next((v for v in routes if v is not edge and host in map(_short, _list(_get(v, "spec", "hosts")))), None)
        route = _route(vs, host) if vs else None
        if vs and len(_list(_get(vs, "spec", "http"))) > 1:
            notes.append(f"VirtualService {_name(vs)} has more than one route. The first one to {host} is read.")
        name = f"edge to {host}" if i == 0 else f"{path[i - 1]} to {host}"
        hop, layer = _hop(name, vs, route)
        hops.append(hop)
        layers.append(layer)
        hop_routes.append((_name(vs), host) if route else None)

    last = services[path[-1]]
    target = deploys[last]
    hpa = next((h for h in kinds.get("HorizontalPodAutoscaler", []) if _get(h, "spec", "scaleTargetRef", "name") == last), None)
    pods = _get(target, "spec", "replicas")
    if pods is None:
        pods = _get(hpa, "spec", "minReplicas", default=1)
    pods = _whole(pods, f"{last}: replicas", 1, 5000)
    max_pods = _get(hpa, "spec", "maxReplicas")
    max_pods = None if max_pods is None else _whole(max_pods, f"{last}: maxReplicas", 1, 10000)
    slots, backlog = _slots(target, facts)

    callers, caller_name = 1, "the edge gateway"
    if len(path) > 1:
        caller_name = services[path[-2]]
        callers = _whole(_get(deploys[caller_name], "spec", "replicas", default=1), f"{caller_name}: replicas", 1, 5000)
    else:
        notes.append("Limits in a DestinationRule count per calling proxy. One edge gateway pod is assumed.")

    conn = pending = retry = None
    for dr in kinds.get("DestinationRule", []):
        cp = _get(dr, "spec", "trafficPolicy", "connectionPool")
        host = _short(_get(dr, "spec", "host", default=""))
        if not cp:
            continue
        if host != path[-1]:
            notes.append(f"Connection limits for {host} are not replayed. Only those for {path[-1]} are.")
            continue
        conn = _get(cp, "tcp", "maxConnections") or None
        pending = _get(cp, "http", "http1MaxPendingRequests") or None
        retry = _get(cp, "http", "maxRetries") or None
        where = f"DestinationRule {_name(dr)}"
        conn = conn and _whole(conn, f"{where}, maxConnections", 1, 2**31 - 1) * callers
        pending = pending and _whole(pending, f"{where}, http1MaxPendingRequests", 1, 2**31 - 1) * callers
        retry = retry and _whole(retry, f"{where}, maxRetries", 1, 2**31 - 1) * callers
        if _get(dr, "spec", "trafficPolicy", "outlierDetection"):
            notes.append("outlierDetection is not replayed.")

    probe = _get(target, "spec", "template", "spec", "containers", 0, "readinessProbe")
    if probe:
        delay = _whole(_get(probe, "initialDelaySeconds", default=0), f"{last}: initialDelaySeconds", 0, 3600)
        ready = float(delay + _whole(_get(probe, "periodSeconds", default=10), f"{last}: periodSeconds", 1, 3600))
    else:
        ready = 30.0
        notes.append(f"{last} has no readinessProbe. New pods are taken to be ready after 30 s.")

    total = facts.client_tries
    for h in hops:
        total *= h.tries
    if total > 1500:
        raise ManifestError(f"The tries multiply to {total} calls for one request. This tool replays up to 1500.")

    client = Client(facts.client_tries, facts.client_timeout_s, facts.client_backoff_s)
    pool = Pool(pods, slots, facts.service_ms / 1000, backlog, conn, pending, retry)
    layers.insert(0, Layer("client SDK", "what you enter", client.tries, client.timeout, None, "any failure"))
    return Reading(
        system=System(facts.rate, client, hops, pool, facts.good_within_s),
        layers=layers,
        pool_name=last,
        callers=callers,
        caller_name=caller_name,
        max_pods=max_pods,
        ready_s=ready,
        edge_route=hop_routes[0] if edge else None,
        hop_routes=hop_routes,
        notes=notes,
    )


# --- patches -------------------------------------------------------------------------------------


def _edit(text: str, kind: str, name: str, change) -> str:
    """Rewrites only the document that holds this object. The others stay as they are, letter by letter."""
    chunks = _chunks(text)
    for i, chunk in enumerate(chunks):
        doc = yaml.load(chunk, Loader=_Loader)
        if not isinstance(doc, dict):
            continue
        items = doc.get("items") if doc.get("kind") == "List" else [doc]
        for o in items or []:
            if isinstance(o, dict) and o.get("kind") == kind and _name(o) == name:
                change(o)
                lead = "".join(re.match(r"^((?:[ \t]*(?:#.*)?\n)*)", chunk)[0])
                tail = "\n" if i < len(chunks) - 1 or chunk.endswith("\n") else ""
                chunks[i] = lead + yaml.safe_dump(doc, sort_keys=False, width=1000).rstrip("\n") + tail
                return _join(text, chunks)
    raise ManifestError(f"{kind} {name} is not in the manifests.")


def _join(text: str, chunks: list[str]) -> str:
    marks = SEPARATOR.findall(text)
    return chunks[0] + "".join(m + c for m, c in zip(marks, chunks[1:], strict=True))


def set_attempts(text: str, got: Reading, hop: int, attempts: int) -> str:
    name, host = got.hop_routes[hop]

    def change(vs):
        route = _route(vs, host)
        route["retries"] = {**_get(route, "retries", default={}), "attempts": attempts}
        if attempts == 0:
            route["retries"] = {"attempts": 0}

    return _edit(text, "VirtualService", name, change)


def _pool_rule(text: str, got: Reading, change) -> str:
    host = got.layers[-1].name.split(" to ")[-1]
    for _, o in _load(text):
        if o.get("kind") == "DestinationRule" and _short(_get(o, "spec", "host", default="")) == host:

            def inner(dr):
                policy = dr["spec"].setdefault("trafficPolicy", {})
                change(policy.setdefault("connectionPool", {}))

            return _edit(text, "DestinationRule", _name(o), inner)
    pool: dict = {}
    change(pool)
    rule = {
        "apiVersion": "networking.istio.io/v1",
        "kind": "DestinationRule",
        "metadata": {"name": host},
        "spec": {"host": host, "trafficPolicy": {"connectionPool": pool}},
    }
    return text.rstrip("\n") + "\n---\n" + yaml.safe_dump(rule, sort_keys=False)


def cap_waiting(text: str, got: Reading, connections: int, pending: int) -> str:
    def change(pool):
        pool.setdefault("tcp", {})["maxConnections"] = connections
        pool.setdefault("http", {})["http1MaxPendingRequests"] = pending

    return _pool_rule(text, got, change)


def cap_retries(text: str, got: Reading, retries: int) -> str:
    return _pool_rule(text, got, lambda pool: pool.setdefault("http", {}).update(maxRetries=retries))


def set_pods(text: str, got: Reading, pods: int) -> str:
    text = _edit(text, "Deployment", got.pool_name, lambda d: d["spec"].update(replicas=pods))
    for _, o in _load(text):
        if o.get("kind") == "HorizontalPodAutoscaler" and _get(o, "spec", "scaleTargetRef", "name") == got.pool_name:

            def change(h):
                h["spec"]["minReplicas"] = pods
                h["spec"]["maxReplicas"] = max(pods, int(h["spec"].get("maxReplicas") or 0))

            return _edit(text, "HorizontalPodAutoscaler", _name(o), change)
    return text


def shed_patch(text: str, got: Reading, share: float) -> str:
    """The edge VirtualService with a fault that turns away `share` of the requests."""
    if not got.edge_route:
        raise ManifestError("There is no VirtualService on a gateway to shed load on.")
    name, host = got.edge_route
    for _, o in _load(text):
        if o.get("kind") == "VirtualService" and _name(o) == name:
            vs = copy.deepcopy(o)
            fault = {"abort": {"percentage": {"value": round(share * 100)}, "httpStatus": 503}}
            _route(vs, host)["fault"] = fault
            return yaml.safe_dump(vs, sort_keys=False, width=1000)
    raise ManifestError(f"VirtualService {name} is not in the manifests.")
