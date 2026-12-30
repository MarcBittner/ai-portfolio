"""Reads the three boxes: cluster YAML (Kubernetes and MetalLB objects), router FRR lines, DNS records."""

import ipaddress
import re

import yaml

MAX_CHARS = 40_000


class BadInput(Exception):
    def __init__(self, box: str, message: str):
        super().__init__(message)
        self.box = box


class _NoAlias(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.events.AliasEvent):
            raise yaml.YAMLError("anchors and aliases are not accepted")
        return super().compose_node(parent, index)


def documents(text: str) -> list[dict]:
    try:
        docs = [d for d in yaml.load_all(text, Loader=_NoAlias) if d is not None]
    except (yaml.YAMLError, RecursionError, ValueError) as e:
        raise BadInput("cluster", f"not readable YAML: {str(e)[:200]}") from e
    if not all(isinstance(d, dict) and isinstance(d.get("kind"), str) for d in docs):
        raise BadInput("cluster", "every document needs a kind")
    return docs


def pool_ranges(spec: dict) -> list[tuple]:
    out = []
    for item in spec["addresses"]:
        if "-" in str(item):
            a, b = (ipaddress.IPv4Address(x.strip()) for x in str(item).split("-"))
        else:
            net = ipaddress.IPv4Network(str(item), strict=False)
            a, b = net[0], net[-1]
        out.append((a, b))
    return out


def _selectors(spec: dict) -> list[dict]:
    return [dict(s.get("matchLabels") or {}) for s in spec.get("nodeSelectors") or []]


def matches(selectors: list[dict], labels: dict) -> bool:
    return not selectors or any(all(labels.get(k) == v for k, v in s.items()) for s in selectors)


def cluster(text: str) -> dict:
    m = {"nodes": {}, "pools": {}, "ads": [], "peers": [], "services": [], "pods": []}
    for d in documents(text):
        kind = d["kind"]
        try:
            meta = d["metadata"]
            name = str(meta["name"])
            spec = d.get("spec") or {}
            if kind == "Node":
                ip = next(a["address"] for a in d["status"]["addresses"] if a["type"] == "InternalIP")
                m["nodes"][name] = {"ip": str(ipaddress.IPv4Address(ip)), "labels": dict(meta.get("labels") or {})}
            elif kind == "IPAddressPool":
                m["pools"][name] = pool_ranges(spec)
            elif kind == "BGPAdvertisement":
                m["ads"].append({"name": name, "pools": list(spec.get("ipAddressPools") or []),
                                 "selectors": _selectors(spec)})
            elif kind == "BGPPeer":
                m["peers"].append({"name": name, "my": int(spec["myASN"]), "peer": int(spec["peerASN"]),
                                   "addr": str(spec["peerAddress"]), "selectors": _selectors(spec)})
            elif kind == "Service":
                if spec.get("type") != "LoadBalancer":
                    continue
                vip = d["status"]["loadBalancer"]["ingress"][0]["ip"]
                selector = dict(spec["selector"])
                m["services"].append({"name": name, "vip": str(ipaddress.IPv4Address(vip)),
                                      "policy": spec.get("externalTrafficPolicy", "Cluster"), "selector": selector,
                                      "dns": (meta.get("annotations") or {}).get("dns")})
            elif kind == "Pod":
                m["pods"].append({"name": name, "labels": dict(meta.get("labels") or {}), "node": spec["nodeName"]})
        except (KeyError, IndexError, TypeError, ValueError, AttributeError, StopIteration) as e:
            raise BadInput("cluster", f"{kind} object is missing or has a wrong field: {e}") from e
    for what, limit in (("nodes", 20), ("services", 20), ("pods", 100), ("pools", 10), ("peers", 10), ("ads", 10)):
        if len(m[what]) > limit:
            raise BadInput("cluster", f"at most {limit} {what}")
    if not m["nodes"] or not m["services"]:
        raise BadInput("cluster", "needs at least one Node and one Service of type LoadBalancer")
    return m


HEADER = re.compile(r"^#\s*router\s+(\S+)\s+(\d+\.\d+\.\d+\.\d+)\s*$")


def routers(text: str) -> tuple[dict, list[str]]:
    out, unread, r = {}, [], None
    for raw in text.splitlines():
        line = raw.strip()
        if head := HEADER.match(line):
            r = out[head[1]] = {"addr": head[2], "asn": None, "neighbors": {}, "max_paths": 1, "lists": {},
                                "no_policy": False}
            continue
        if not line or line.startswith(("!", "#")):
            continue
        if r is None:
            raise BadInput("routers", "start each router with a line: # router NAME ADDRESS")
        if x := re.match(r"router bgp (\d+)$", line):
            r["asn"] = int(x[1])
        elif x := re.match(r"neighbor (\S+) remote-as (\d+)$", line):
            r["neighbors"].setdefault(x[1], {})["as"] = int(x[2])
        elif x := re.match(r"neighbor (\S+) prefix-list (\S+) in$", line):
            r["neighbors"].setdefault(x[1], {})["list"] = x[2]
        elif x := re.match(r"neighbor (\S+) route-map \S+ in$", line):
            r["neighbors"].setdefault(x[1], {})["map"] = True
        elif x := re.match(r"maximum-paths (\d+)$", line):
            r["max_paths"] = int(x[1])
        elif line == "no bgp ebgp-requires-policy":
            r["no_policy"] = True
        elif x := re.match(r"ip prefix-list (\S+) (?:seq \d+ )?(permit|deny) (\S+)((?: (?:ge|le) \d+)*)$", line):
            try:
                net = ipaddress.IPv4Network(x[3], strict=False)
            except ValueError as e:
                raise BadInput("routers", f"not a network: {x[3]}") from e
            bounds = dict(re.findall(r"(ge|le) (\d+)", x[4]))
            r["lists"].setdefault(x[1], []).append(
                (x[2], net, int(bounds.get("ge", 0)), int(bounds.get("le", 0))))
        else:
            unread.append(line[:100])
    if not out:
        raise BadInput("routers", "start each router with a line: # router NAME ADDRESS")
    if len(out) > 4:
        raise BadInput("routers", "at most 4 routers")
    for name, r in out.items():
        if r["asn"] is None:
            raise BadInput("routers", f"{name} has no 'router bgp N' line")
    return out, unread[:20]


def dns(text: str) -> dict:
    out = {}
    for raw in text.splitlines():
        line = raw.split(";")[0].strip()
        if not line:
            continue
        x = re.match(r"(\S+)\s+(\d+)\s+(?:IN\s+)?A\s+(\S+)$", line)
        if not x:
            raise BadInput("dns", f"expected 'name ttl A address', got: {line[:80]}")
        out[x[1].rstrip(".")] = (int(x[2]), x[3])
    return out


def read(files: dict) -> dict:
    for box, text in files.items():
        if len(text) > MAX_CHARS:
            raise BadInput(box, f"at most {MAX_CHARS} characters")
    m = cluster(files["cluster"])
    m["routers"], m["unread"] = routers(files["routers"])
    m["dns"] = dns(files["dns"])
    return m
