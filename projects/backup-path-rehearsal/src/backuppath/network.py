"""Put the parsed configs, the cabling and the services together into one checked network."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Interface, IPv4Network

import yaml

from . import parse_asa, parse_huawei, parse_junos
from .model import Device, InputError

MAX_BYTES = 400_000
MAX_DEVICES = 30
MAX_SERVICES = 40
MAX_WINDOWS = 12
MAX_CABLES = 300
MAX_INTERFACES = 1500
MAX_YAML = 60_000
MAX_LINE = 1000
SPECIAL = ("cabling.yaml", "services.yaml", "windows.yaml")
LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
OPENING = (yaml.BlockMappingStartToken, yaml.BlockSequenceStartToken, yaml.FlowMappingStartToken, yaml.FlowSequenceStartToken)
CLOSING = (yaml.BlockEndToken, yaml.FlowMappingEndToken, yaml.FlowSequenceEndToken)
PROTOS = {"tcp", "udp", "icmp", "esp"}


@dataclass
class Host:
    name: str
    ip: IPv4Interface
    gateway: IPv4Address | None
    mtu: int = 1500
    internet: bool = False


@dataclass
class Provider:
    name: str
    asn: int
    ip: IPv4Interface
    announces: list[IPv4Network]


@dataclass
class Cable:
    id: str
    a: tuple[str, str]  # (node, port)
    b: tuple[str, str]
    mtu: int = 9216
    name: str | None = None


@dataclass
class Service:
    name: str
    src: str
    dst: IPv4Address
    dst_label: str
    proto: str
    port: int
    size: int
    blocked: bool


@dataclass
class Window:
    id: str
    title: str
    start: int  # minutes after midnight of the evening's date; 01:00 is 25 * 60
    minutes: int
    down: list[str]
    fixed: bool = False

    @property
    def end(self) -> int:
        return self.start + self.minutes


@dataclass
class Network:
    devices: dict[str, Device]
    nodes: dict[str, str]  # node -> device; an ASA pair has two nodes
    hosts: dict[str, Host]
    providers: dict[str, Provider]
    cables: list[Cable]
    services: list[Service]
    windows: list[Window]
    warnings: list[str] = field(default_factory=list)

    def kind(self, node: str) -> str:
        if node in self.nodes:
            return self.devices[self.nodes[node]].vendor
        return "host" if node in self.hosts else "provider"

    def targets(self) -> list[str]:
        """Everything a maintenance window can take away."""
        return list(self.nodes) + list(self.providers) + [c.name for c in self.cables if c.name]


def detect(text: str) -> str:
    if re.search(r"^\s*set (system|interfaces|protocols|routing-options|policy-options|version)\b", text, re.MULTILINE):
        return "junos"
    if parse_junos.is_curly(text):
        return "junos"
    if re.search(r"^\s*(sysname |vlan batch|interface (Vlanif|Eth-Trunk|\d+GE|GE|LoopBack))", text, re.MULTILINE):
        return "huawei"
    if re.search(r"^\s*(ASA Version|nameif |access-group |same-security-traffic|crypto map |route \S+ \d)", text, re.MULTILINE):
        return "asa"
    return ""


PARSERS = {"junos": parse_junos.parse, "huawei": parse_huawei.parse, "asa": parse_asa.parse}


def parse_config(file: str, text: str) -> Device:
    vendor = detect(text)
    if not vendor:
        raise InputError(f"{file}: this does not look like a Junos, Huawei CloudEngine or Cisco ASA config")
    device = PARSERS[vendor](file.rsplit(".", 1)[0], file, text)
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,40}", device.name):
        raise InputError(f"{file}: the device name '{device.name[:40]}' has characters that are not allowed")
    return device


def _yaml(file: str, text: str) -> dict:
    if len(text) > MAX_YAML:
        raise InputError(f"{file} is too large; the limit is {MAX_YAML // 1000} kB")
    try:
        depth = 0
        for t in yaml.scan(text, Loader=LOADER):
            # Aliases can blow a small file up into a huge one, deep nesting can exhaust the stack.
            if isinstance(t, yaml.AliasToken):
                raise InputError(f"{file}: YAML aliases are not accepted")
            depth += isinstance(t, OPENING) - isinstance(t, CLOSING)
            if depth > 20:
                raise InputError(f"{file} line {t.start_mark.line + 1}: nested too deeply")
        data = yaml.load(text, Loader=LOADER)
    except InputError:
        raise
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        raise InputError(f"{file}{f' line {mark.line + 1}' if mark else ''}: not valid YAML") from None
    except (ValueError, RecursionError):
        raise InputError(f"{file}: not valid YAML") from None
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise InputError(f"{file}: expected a mapping at the top")
    return data


def _items(data: dict, key: str, file: str) -> list:
    v = data.get(key) or []
    if not isinstance(v, list):
        raise InputError(f"{file}: '{key}' must be a list")
    return v


def _field(item, key: str, file: str, what: str):
    if not isinstance(item, dict) or key not in item or item[key] is None:
        raise InputError(f"{file}: every entry under '{what}' needs '{key}'")
    return item[key]


def _name(value, file: str) -> str:
    s = str(value)
    if not re.fullmatch(r"[A-Za-z0-9_./-]{1,40}", s):
        raise InputError(f"{file}: '{s[:40]}' is not usable as a name (letters, digits, - _ . /)")
    return s


def _int(value, low: int, high: int, message: str) -> int:
    if isinstance(value, bool) or not str(value).isdigit() or not low <= int(value) <= high:
        raise InputError(f"{message} must be a whole number from {low} to {high}, not '{str(value)[:20]}'")
    return int(value)


def _ip(value, kind, message: str):
    try:
        return kind(str(value))
    except ValueError:
        raise InputError(f"{message}: '{str(value)[:40]}' is not a valid IPv4 address or network") from None


def clock(value) -> int:
    # YAML reads an unquoted 22:00 as the base-60 integer 1320.
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 24 * 60:
        t = value
    else:
        m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", str(value))
        if not m:
            raise InputError(f"windows.yaml: '{str(value)[:20]}' is not a time like 22:00")
        t = int(m[1]) * 60 + int(m[2])
    return t + 24 * 60 if t < 12 * 60 else t


def show_clock(t: int) -> str:
    return f"{t // 60 % 24:02d}:{t % 60:02d}"


def _end(text: str, hosts, counters: dict[str, int], file: str) -> tuple[str, str]:
    node, _, port = text.strip().partition(":")
    if not port:
        counters[node] = counters.get(node, 0) + 1
        port = f"nic{counters[node]}"
    return _name(node, file), port.strip()


def load(files: dict[str, str]) -> Network:
    if sum(len(v) for v in files.values()) > MAX_BYTES:
        raise InputError(f"the files are too large together; the limit is {MAX_BYTES // 1000} kB")
    for name, text in files.items():
        if not re.fullmatch(r"[A-Za-z0-9_. -]{1,60}", name):
            raise InputError(f"'{name[:60]}' is not usable as a file name")
        if any(len(ln) > MAX_LINE for ln in text.splitlines()):
            raise InputError(f"{name}: a line is longer than {MAX_LINE} characters")
    configs = {k: v for k, v in files.items() if k not in SPECIAL}
    if not configs:
        raise InputError("there is no device config to read")
    if len(configs) > MAX_DEVICES:
        raise InputError(f"{len(configs)} device configs; the limit is {MAX_DEVICES}")
    devices: dict[str, Device] = {}
    for file, text in configs.items():
        d = parse_config(file, text)
        if d.name in devices:
            raise InputError(f"{file}: the name '{d.name}' is already used by {devices[d.name].file}")
        devices[d.name] = d
    if sum(len(d.ifaces) for d in devices.values()) > MAX_INTERFACES:
        raise InputError(f"more than {MAX_INTERFACES} interfaces in total")
    nodes: dict[str, str] = {}
    for d in devices.values():
        for node in [f"{d.name}/primary", f"{d.name}/secondary"] if d.failover else [d.name]:
            nodes[node] = d.name

    f = "cabling.yaml"
    data = _yaml(f, files.get(f, ""))
    providers = {}
    for p in _items(data, "providers", f):
        n = _name(_field(p, "name", f, "providers"), f)
        announces = p.get("announces", ["0.0.0.0/0"])
        if not isinstance(announces, list):
            raise InputError(f"{f}: 'announces' of {n} must be a list")
        providers[n] = Provider(
            n,
            _int(_field(p, "as", f, "providers"), 1, 2**32 - 1, f"{f}: the AS number of {n}"),
            _ip(_field(p, "ip", f, "providers"), IPv4Interface, f"{f}: {n}"),
            [_ip(x, IPv4Network, f"{f}: {n}") for x in announces],
        )
    hosts = {}
    for h in _items(data, "hosts", f):
        n = _name(_field(h, "name", f, "hosts"), f)
        internet = h.get("on") == "internet" or h.get(True) == "internet"  # YAML 1.1 reads the key `on` as true
        gw = h.get("gateway")
        hosts[n] = Host(
            n,
            _ip(_field(h, "ip", f, "hosts"), IPv4Interface, f"{f}: {n}"),
            _ip(gw, IPv4Address, f"{f}: gateway of {n}") if gw else None,
            _int(h.get("mtu", 1500), 576, 9216, f"{f}: mtu of {n}"),
            internet,
        )
    for n in list(providers) + list(hosts):
        if n in nodes or n in devices or (n in providers and n in hosts):
            raise InputError(f"{f}: the name '{n}' is used twice")

    cables: list[Cable] = []
    used: dict[tuple[str, str], str] = {}
    counters: dict[str, int] = {}
    for c in _items(data, "cables", f):
        text, name, mtu = (c, None, 9216) if isinstance(c, str) else (None, None, 9216)
        if isinstance(c, dict):
            text = str(_field(c, "link", f, "cables"))
            name = _name(c["name"], f) if c.get("name") else None
            mtu = _int(c.get("mtu", 9216), 576, 9216, f"{f}: mtu of '{text}'")
        halves = str(text).split(" -- ")
        if len(halves) != 2:
            raise InputError(f"{f}: '{str(text)[:80]}' should look like 'node:port -- node:port'")
        ends = []
        for half in halves:
            node, port = _end(half, hosts, counters, f)
            if node in devices and node not in nodes:
                raise InputError(f"{f}: {node} is a failover pair; write {node}/primary or {node}/secondary")
            if node in nodes:
                if port not in devices[nodes[node]].ifaces:
                    raise InputError(f"{f}: {node} has no interface '{port}' in {devices[nodes[node]].file}")
            elif node not in hosts and node not in providers:
                raise InputError(f"{f}: '{node}' is not a device, host or provider")
            if (node, port) in used:
                raise InputError(f"{f}: {node}:{port} has two cables")
            used[(node, port)] = str(text)
            ends.append((node, port))
        cid = f"{ends[0][0]}:{ends[0][1]} -- {ends[1][0]}:{ends[1][1]}"
        if name and (name in nodes or name in hosts or name in providers or any(x.name == name for x in cables)):
            raise InputError(f"{f}: the name '{name}' is used twice")
        if len(cables) == MAX_CABLES:
            raise InputError(f"{f}: more than {MAX_CABLES} cables")
        cables.append(Cable(cid, ends[0], ends[1], mtu, name))

    f = "services.yaml"
    services = []
    for s in _items(_yaml(f, files.get(f, "")), "services", f):
        n = str(_field(s, "name", f, "services"))[:80]
        src, dst = str(_field(s, "from", f, "services")), str(_field(s, "to", f, "services"))
        if src not in hosts:
            raise InputError(f"{f}: '{n}' starts at '{src}', which is not a host in cabling.yaml")
        proto, _, port = str(s.get("port", "icmp")).partition("/")
        if proto not in PROTOS or (proto in ("tcp", "udp") and not port):
            raise InputError(f"{f}: '{n}' needs a port like tcp/443")
        expect = s.get("expect", "works")
        if expect not in ("works", "blocked"):
            raise InputError(f"{f}: 'expect' of '{n}' must be works or blocked")
        address = hosts[dst].ip.ip if dst in hosts else _ip(dst, IPv4Address, f"{f}: '{n}' goes to")
        services.append(
            Service(
                n, src, address, dst, proto,
                _int(port, 1, 65535, f"{f}: the port of '{n}'") if port else 0,
                _int(s.get("packet", 1500), 64, 9216, f"{f}: 'packet' of '{n}'"),
                expect == "blocked",
            )
        )
    if not services:
        raise InputError("services.yaml: list at least one service, or there is nothing to rehearse")
    if len(services) > MAX_SERVICES:
        raise InputError(f"services.yaml: {len(services)} services; the limit is {MAX_SERVICES}")
    if len({s.name for s in services}) != len(services):
        raise InputError("services.yaml: two services have the same name")

    net = Network(devices, nodes, hosts, providers, cables, services, [])
    f = "windows.yaml"
    for w in _items(_yaml(f, files.get(f, "")), "windows", f):
        wid = _name(_field(w, "id", f, "windows"), f)
        down = _field(w, "down", f, "windows")
        down = [str(x) for x in (down if isinstance(down, list) else [down])]
        for x in down:
            if x not in net.targets():
                hint = f"; write {x}/primary or {x}/secondary" if x in devices else ""
                raise InputError(f"{f}: '{x[:40]}' is not a device, provider or named cable{hint}")
        if not down or any(x.id == wid for x in net.windows):
            raise InputError(f"{f}: window '{wid}' takes nothing down, or its id is used twice")
        net.windows.append(
            Window(
                wid, str(w.get("title", wid))[:80], clock(_field(w, "start", f, "windows")),
                _int(_field(w, "minutes", f, "windows"), 5, 600, f"{f}: the length of '{wid}'"),
                down, bool(w.get("fixed", False)),
            )
        )
    if len(net.windows) > MAX_WINDOWS:
        raise InputError(f"{f}: {len(net.windows)} windows; the limit is {MAX_WINDOWS}")
    _crosscheck(net)
    return net


def _crosscheck(net: Network) -> None:
    owners: dict[IPv4Address, str] = {}
    for d in net.devices.values():
        for i in d.ifaces.values():
            for ip in filter(None, [i.ip and i.ip.ip, i.standby]):
                here = f"{d.name} {i.name}"
                if ip in owners:
                    net.warnings.append(f"{ip} is configured twice: on {owners[ip]} and on {here}")
                owners[ip] = here
            for ref in filter(None, [i.acl_in, i.acl_out]):
                if ref not in d.acls:
                    net.warnings.append(f"{d.file}: {i.name} uses filter '{ref}', which does not exist")
    for h in net.hosts.values():
        if not h.internet and not any(h.name in (c.a[0], c.b[0]) for c in net.cables):
            raise InputError(f"cabling.yaml: host '{h.name}' has no cable")
