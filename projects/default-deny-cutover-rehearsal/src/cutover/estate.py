"""All files together: which device a packet meets next, and the plan and traffic log around them."""
import csv
import datetime as dt
import io
import re
from dataclasses import dataclass, field

import yaml

from . import asa, cloud
from .asa import Asa
from .cloud import Cloud
from .net import InputError, Packet, Rule, check_clock, cidr, ip, show

EVERY = {"day": 1, "week": 7, "month": 31, "quarter": 92, "year": 366}
PORT = re.compile(r"(tcp|udp)/(\d+)(?:-(\d+))?$")
MAX_FLOWS, MAX_SERVICES, MAX_FILES = 5000, 60, 12


@dataclass(frozen=True)
class Segment:
    name: str
    at: str
    net: tuple
    kind: str


@dataclass
class Service:
    name: str
    segments: list
    hosts: tuple | None
    to: tuple
    ports: list
    groups: list
    every: str
    owner: str
    if_cut: str


@dataclass(frozen=True)
class Flow:
    day: str
    at: str
    src: int
    dst: int
    proto: str
    port: int
    group: str
    sessions: int


@dataclass
class Hop:
    device: str
    kind: str
    where: str
    src: int
    dst: int
    permit: bool
    rule: Rule | None
    note: str
    came: str = ""
    moved: str = ""


@dataclass
class Trace:
    result: str  # permit, deny, lost (no route), local (never crosses a device)
    hops: list
    note: str = ""


@dataclass
class Estate:
    devices: dict = field(default_factory=dict)
    log: tuple = ("", "")
    waves: list = field(default_factory=list)
    members: dict = field(default_factory=dict)
    segments: list = field(default_factory=list)
    services: list = field(default_factory=list)
    flows: list = field(default_factory=list)

    def owner_of(self, address: int) -> tuple[str, str]:
        for name, d in self.devices.items():
            if isinstance(d, Cloud):
                if d.attachment == address:
                    return name, ""
            else:
                for i in d.interfaces.values():
                    if i.address == address:
                        return name, i.name
        return "", ""

    def packet(self, src: int, dst: int, proto: str, port: int, group: str = "") -> Packet:
        return Packet(src, dst, proto, port, frozenset([group, *self.members.get(group, [])]) if group else frozenset())

    def trace(self, p: Packet, at: str, day: str, wave: int) -> Trace:
        check_clock()
        name, _, came = at.partition("/")
        hops: list[Hop] = []
        for step in range(9):
            d = self.devices[name]
            if isinstance(d, Cloud):
                if step == 0 and not any(lo <= p.dst <= hi for lo, hi in d.nets):
                    name, came = self.owner_of(d.gateway)
                    if not name:
                        return Trace("lost", hops, f"the gateway of {d.name} is in none of the files")
                    continue
                ok, rule, note = d.decide(p, day, wave)
                hops.append(Hop(name, d.kind, rule.owner if rule else d.group_of(p.dst), p.src, p.dst, ok, rule, note))
                return Trace("permit" if ok else "deny", hops)
            q = d.translate_in(p, came)
            way = d.egress(q.dst)
            if way is None:
                return Trace("lost", hops, f"{name} has no route to {show(q.dst)}")
            leaves, following = way
            if leaves.name == came:
                if following is None:
                    return Trace("local", hops, "source and destination share a segment, so no firewall sees this traffic")
                if not d.hairpin:
                    hops.append(Hop(name, d.kind, came, p.src, p.dst, False, None, f"it would leave through {came}, where it came in", came))
                    return Trace("deny", hops)
            ok, rule, note = d.decide(q, came, leaves, day, wave)
            hop = Hop(name, d.kind, d.bound.get(came, came), q.src, q.dst, ok, rule, note, came)
            hops.append(hop)
            if not ok:
                return Trace("deny", hops)
            p = d.translate_out(q, came, leaves.name)
            if p.src != q.src:
                hop.moved = f"{show(q.src)} becomes {show(p.src)}"
            if following is None:
                return Trace("permit", hops)
            name, came = self.owner_of(following)
            if not name:
                return Trace("permit", hops, f"leaves through {leaves.name} to {show(following)}, which is in none of the files")
        return Trace("lost", hops, "the routes go round in a loop")

    def points(self) -> list[int]:
        """Every address at which some rule, route or translation can change its answer."""
        edges: set[int] = set()
        nats = []

        def add(ranges):
            for lo, hi in ranges:
                edges.update((lo, hi + 1))
        for d in self.devices.values():
            if isinstance(d, Asa):
                nats += [(real, mapped) for _, _, real, mapped in d.nats]
                add(i.net for i in d.interfaces.values())
                add(r[1] for r in d.routes)
                lists = [[a.rule for a in entries if a.rule] for entries in d.lists.values()]
            else:
                add(d.nets)
                add(net for net, _ in d.subnets)
                add((h, h) for h in d.hosts)
                lists = list(d.groups.values())
            for rules in lists:
                for r in rules:
                    add(r.src)
                    add(r.dst)
        for real, mapped in nats:
            add((real, mapped))
            edges |= {e - mapped[0] + real[0] for e in edges if mapped[0] <= e <= mapped[1] + 1}
            edges |= {e - real[0] + mapped[0] for e in edges if real[0] <= e <= real[1] + 1}
        return sorted(edges)

    def port_edges(self) -> list[int]:
        out: set[int] = set()
        for d in self.devices.values():
            lists = [[a.rule for a in e if a.rule] for e in d.lists.values()] if isinstance(d, Asa) else d.groups.values()
            for rules in lists:
                for r in rules:
                    for lo, hi in r.ports:
                        out.update((lo, hi + 1))
        return sorted(out)


def slices(span: tuple[int, int], edges: list[int]) -> list[tuple[int, int]]:
    """Cut a range at the edges; inside one slice every answer is the same."""
    lo, hi = span
    cuts = [lo, *(e for e in edges if lo < e <= hi), hi + 1]
    return [(a, b - 1) for a, b in zip(cuts, cuts[1:], strict=False)]


def day_of(value, what: str) -> str:
    try:
        return dt.date.fromisoformat(str(value)).isoformat()
    except ValueError:
        raise InputError(f"{what}: {str(value)[:40]!r} is not a date like 2026-12-01") from None


def items(data: dict, key: str) -> list[dict]:
    found = data.get(key)
    if not isinstance(found, list) or not found or not all(isinstance(x, dict) for x in found):
        raise InputError(f"plan.yaml: {key} must be a list with at least one entry")
    return found


def words(value) -> list[str]:
    return [] if value is None else [str(v) for v in value] if isinstance(value, list) else [str(value)]


class NoAliases(yaml.SafeLoader):
    """A few aliases of aliases can grow into gigabytes, and a plan needs none."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise InputError(f"plan.yaml line {self.peek_event().start_mark.line + 1}: aliases like *name are not read")
        return super().compose_node(parent, index)


def read_plan(text: str, e: Estate) -> None:
    try:
        data = yaml.load(text, NoAliases)
    except InputError:
        raise
    except RecursionError:
        raise InputError("plan.yaml: nested too deep") from None
    except (yaml.YAMLError, ValueError) as err:
        mark = getattr(err, "problem_mark", None)
        raise InputError(f"plan.yaml{f' line {mark.line + 1}' if mark else ''}: cannot be read as YAML") from None
    if not isinstance(data, dict):
        raise InputError("plan.yaml: expected log, waves, segments and services")
    log = data.get("log")
    if not isinstance(log, dict) or not {"from", "to"} <= set(log):
        raise InputError("plan.yaml: log needs from and to")
    e.log = day_of(log["from"], "plan.yaml log from"), day_of(log["to"], "plan.yaml log to")
    if not 0 <= (dt.date.fromisoformat(e.log[1]) - dt.date.fromisoformat(e.log[0])).days < 100:
        raise InputError("plan.yaml: the log must cover 1 to 100 days")
    try:
        for w in items(data, "waves"):
            e.waves.append({"number": int(w["number"]), "name": str(w["name"]), "date": day_of(w["date"], f"plan.yaml wave {w['number']}")})
        if [w["number"] for w in e.waves] != list(range(1, len(e.waves) + 1)):
            raise InputError("plan.yaml: number the waves 1, 2, 3 in order")
        if len(e.waves) > 10:
            raise InputError("plan.yaml: at most 10 waves")
        e.members = {str(k): words(v) for k, v in (data.get("memberships") or {}).items()}
        for s in items(data, "segments"):
            seg = Segment(str(s["name"]), str(s["at"]), cidr(s["cidr"]), str(s["kind"]))
            if seg.kind not in ("staff", "devices", "servers", "partner"):
                raise InputError(f"plan.yaml: segment {seg.name}: kind is staff, devices, servers or partner")
            name, _, iface = seg.at.partition("/")
            d = e.devices.get(name)
            if d is None or (isinstance(d, Asa) and iface not in d.interfaces):
                raise InputError(f"plan.yaml: segment {seg.name}: {seg.at} is in none of the files. Known: {', '.join(places(e))}")
            e.segments.append(seg)
        known = {s.name: s for s in e.segments}
        for s in items(data, "services"):
            name = str(s["name"])
            missing = [x for x in words(s["from"]) if x not in known]
            if missing:
                raise InputError(f"plan.yaml: service {name}: no segment is called {missing[0]!r}")
            ports = []
            for word in words(s["ports"]):
                m = PORT.match(word)
                if not m or not int(m[2]) <= int(m[3] or m[2]) <= 65535:
                    raise InputError(f"plan.yaml: service {name}: write ports as tcp/443 or udp/16384-32767, not {word[:30]!r}")
                ports.append((m[1], (int(m[2]), int(m[3] or m[2]))))
            every = str(s.get("every", "day"))
            if every not in EVERY:
                raise InputError(f"plan.yaml: service {name}: every is one of {', '.join(EVERY)}")
            hosts = tuple(address(h) for h in words(s.get("hosts"))) or None
            e.services.append(Service(name, [known[x] for x in words(s["from"])], hosts, address(s["to"]), ports,
                                      words(s.get("group")), every, str(s.get("owner", "")), str(s.get("if_cut", ""))))
    except KeyError as err:
        raise InputError(f"plan.yaml: an entry has no {err}") from None
    except (TypeError, ValueError, OverflowError) as err:
        raise err if isinstance(err, InputError) else InputError(f"plan.yaml: {err}") from None
    names = [s.name for s in e.services]
    if len(names) > MAX_SERVICES:
        raise InputError(f"plan.yaml: at most {MAX_SERVICES} services in this demo")
    if len(set(names)) != len(names) or len({s.name for s in e.segments}) != len(e.segments):
        raise InputError("plan.yaml: two services or two segments have the same name")


def address(text) -> tuple[int, int]:
    return cidr(text if "/" in str(text) else f"{text}/32")


def places(e: Estate) -> list[str]:
    return [f"{n}/{i}" for n, d in e.devices.items() if isinstance(d, Asa) for i in d.interfaces] + [
        n for n, d in e.devices.items() if isinstance(d, Cloud)]


def read_flows(text: str, e: Estate) -> None:
    rows = csv.DictReader(io.StringIO(text.strip()))
    need = ["day", "ingress", "src", "dst", "proto", "dport", "user_group", "sessions"]
    if rows.fieldnames is None or [f.strip() for f in rows.fieldnames] != need:
        raise InputError(f"flows.csv line 1: the columns must be {','.join(need)}")
    known = set(places(e))
    for n, r in enumerate(rows, 2):
        if n > MAX_FLOWS + 1:
            raise InputError(f"flows.csv: at most {MAX_FLOWS} lines in this demo")
        try:
            f = Flow(day_of(r["day"], "day"), r["ingress"], ip(r["src"]), ip(r["dst"]), r["proto"].lower(), int(r["dport"]),
                     (r["user_group"] or "").replace("\\\\", "\\"), int(r["sessions"]))
        except InputError as err:
            raise InputError(f"flows.csv line {n}: {err}") from None
        except (TypeError, ValueError, AttributeError):
            raise InputError(f"flows.csv line {n}: needs 8 values, with numbers for dport and sessions") from None
        if f.at not in known:
            raise InputError(f"flows.csv line {n}: {f.at[:40]!r} is no device/interface in the files")
        if f.proto not in ("tcp", "udp", "icmp") or not 0 <= f.port <= 65535:
            raise InputError(f"flows.csv line {n}: proto is tcp, udp or icmp and dport 0 to 65535")
        if not e.log[0] <= f.day <= e.log[1]:
            raise InputError(f"flows.csv line {n}: {f.day} is outside the log dates in plan.yaml")
        e.flows.append(f)


def load(files: dict[str, str]) -> Estate:
    if len(files) > MAX_FILES:
        raise InputError(f"at most {MAX_FILES} files")
    e = Estate()
    for file, text in files.items():
        if file in ("plan.yaml", "flows.csv"):
            continue
        name, _, ending = file.rpartition(".")
        if ending not in ("cfg", "json"):
            raise InputError(f"{file[:60]}: use .cfg for a Cisco ASA, .json for AWS or Azure, plan.yaml and flows.csv")
        d = asa.read(text, file) if ending == "cfg" else cloud.read(text, file)
        d.name = name
        e.devices[name] = d
    if not e.devices:
        raise InputError("There is no firewall or cloud file")
    for file, reader in (("plan.yaml", read_plan), ("flows.csv", read_flows)):
        if file not in files:
            raise InputError(f"{file} is missing")
        reader(files[file], e)
    return e
