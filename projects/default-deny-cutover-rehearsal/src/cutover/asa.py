"""Cisco ASA running-config: interfaces, routes, static NAT, objects, time ranges and extended access lists."""
import datetime as dt
import functools
import re
from dataclasses import dataclass, field

from .net import ADDED, ALL_PORTS, ANY, MAX_ADDRESSES, MAX_RULES, WAVE, InputError, Packet, Rule, first_match, ip, masked, show_range

PORTS = {"domain": 53, "https": 443, "www": 80, "http": 80, "ssh": 22, "sip": 5060, "ldap": 389, "ldaps": 636, "kerberos": 88,
         "smtp": 25, "ntp": 123, "ftp": 21, "telnet": 23, "snmp": 161, "syslog": 514, "sqlnet": 1521}
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]


@dataclass
class Interface:
    name: str
    level: int = 0
    address: int = 0
    net: tuple = (0, 0)


@dataclass
class Ace:
    """An access list entry as written: a remark, or a rule."""
    text: str
    row: int
    rule: Rule | None = None
    wave: int = 0
    added: int = 0


@dataclass
class Asa:
    name: str
    interfaces: dict = field(default_factory=dict)
    routes: list = field(default_factory=list)
    nats: list = field(default_factory=list)  # (inside, outside, real, mapped)
    lists: dict = field(default_factory=dict)
    bound: dict = field(default_factory=dict)  # interface -> list
    ends: dict = field(default_factory=dict)  # time range -> ISO date
    skipped: list = field(default_factory=list)
    hairpin: bool = False
    peers: bool = False  # interfaces of one security level may talk to each other

    kind = "Cisco ASA"

    def rules(self, interface: str) -> list[Rule]:
        return [a.rule for a in self.lists.get(self.bound.get(interface, ""), []) if a.rule]

    def egress(self, dst: int) -> tuple[Interface, int | None] | None:
        """The interface towards dst and the next hop, None when dst is attached."""
        for i in self.interfaces.values():
            if i.net[0] <= dst <= i.net[1]:
                return i, None
        found = [r for r in self.routes if r[1][0] <= dst <= r[1][1]]
        if not found:
            return None
        best = min(found, key=lambda r: r[1][1] - r[1][0])
        return self.interfaces[best[0]], best[2]

    def decide(self, p: Packet, came: str, leaves: Interface, day: str, wave: int) -> tuple[bool, Rule | None, str]:
        if self.interfaces[came].level == leaves.level and leaves.name != came and not self.peers:
            return False, None, (f"{came} and {leaves.name} both have security level {leaves.level}, and the file has no "
                                 "'same-security-traffic permit inter-interface'")
        if came not in self.bound:
            ok = self.interfaces[came].level >= leaves.level
            return ok, None, f"no access list on {came}; security level {self.interfaces[came].level} to {leaves.level}"
        rule = first_match(self.rules(came), p, day, wave)
        if rule:
            return rule.permit, rule, ""
        return False, None, f"end of {self.bound[came]}: nothing matched, so it is dropped"

    def translate_in(self, p: Packet, came: str) -> Packet:
        for _, out, real, mapped in self.nats:
            if out == came and mapped[0] <= p.dst <= mapped[1]:
                return p.moved(dst=p.dst - mapped[0] + real[0])
        return p

    def translate_out(self, p: Packet, came: str, leaves: str) -> Packet:
        for inside, out, real, mapped in self.nats:
            if inside in (came, "any") and out == leaves and real[0] <= p.src <= real[1]:
                return p.moved(src=p.src - real[0] + mapped[0])
        return p


class Reader:
    def __init__(self, text: str, file: str):
        self.file, self.rows = file, text.splitlines()
        self.fw = Asa(name=file)
        self.nets: dict[str, list] = {}
        self.services: dict[str, list] = {}
        self.pending_nat: list = []
        self.block = ("", "")
        self.wave = self.added = 0
        self.iface: Interface | None = None
        self.table: dict | None = None
        self.groups_used: list = []
        self.rules = self.size = 0

    def fail(self, row: int, why: str):
        raise InputError(f"{self.file} line {row}: {why}")

    def read(self) -> Asa:
        for row, raw in enumerate(self.rows, 1):
            line = raw.strip()
            if not line or line.startswith(("!", ":")):
                continue
            try:
                self.sub(row, line.split()) if raw[0] == " " else self.top(row, line.split(), line)
            except InputError as e:
                if str(e).startswith(self.file):
                    raise
                self.fail(row, str(e))
            except (IndexError, ValueError, StopIteration):
                self.fail(row, f"cannot read {line[:90]!r}")
        fw = self.fw
        fw.interfaces = {n: i for n, i in fw.interfaces.items() if i.address}
        if not fw.interfaces:
            raise InputError(f"{self.file}: no interface with nameif and ip address")
        for row, inside, out, a, b in self.pending_nat:
            real, mapped = (self.named(self.nets, x, row) for x in (a, b))
            if len(real) != 1 or len(mapped) != 1 or real[0][1] - real[0][0] != mapped[0][1] - mapped[0][0]:
                self.fail(row, "static NAT needs two networks of the same size")
            fw.nats.append((inside, out, real[0], mapped[0]))
        for row, name, where in [(r, n, i) for r, n, i in self.groups_used if i not in fw.interfaces]:
            self.fail(row, f"access-group {name} names the interface {where}, which this file does not have")
        for i, *_ in fw.routes:
            if i not in fw.interfaces:
                raise InputError(f"{self.file}: a route uses the interface {i}, which this file does not have")
        for name in fw.bound.values():
            if name not in fw.lists:
                raise InputError(f"{self.file}: access-group binds {name}, but there is no such access list")
        return fw

    def named(self, table: dict, name: str, row: int) -> list:
        if name not in table:
            self.fail(row, f"{name[:60]!r} is not defined above this line")
        if name == self.block[1] and table is self.table:
            self.fail(row, f"{name[:60]!r} contains itself")
        return table[name]

    def grow(self, more: int, row: int):
        self.size += more
        if self.size > MAX_ADDRESSES:
            self.fail(row, f"the groups of this file hold more than {MAX_ADDRESSES} addresses, too many for this demo")

    def top(self, row: int, w: list, line: str):
        self.block, self.iface, self.table = ("", ""), None, None
        head = w[0]
        if head == "hostname":
            self.fw.name = w[1]
        elif head == "interface":
            self.iface = Interface(w[1])
            self.block = ("interface", w[1])
        elif head in ("object", "object-group") and w[1] in ("network", "service"):
            table = self.nets if w[1] == "network" else self.services
            table[w[2]] = []
            self.table = table
            self.block = (w[1], w[2])
        elif head == "time-range":
            self.block = ("time-range", w[1])
            self.fw.ends[w[1]] = ""
        elif head == "route":
            self.fw.routes.append((w[1], masked(w[2], w[3]), ip(w[4])))
        elif head == "nat":
            inside, out = w[1].strip("()").split(",")
            if w[2:4] != ["source", "static"] or len(w) != 6:
                self.fail(row, "only 'nat (a,b) source static REAL MAPPED' is read")
            self.pending_nat.append((row, inside, out, w[4], w[5]))
        elif head == "access-group":
            if w[2:4] != ["in", "interface"]:
                self.fail(row, "only 'access-group NAME in interface NAME' is read")
            self.fw.bound[w[4]] = w[1]
            self.groups_used.append((row, w[1], w[4]))
        elif head == "access-list":
            self.ace(row, w, line)
        elif line == "same-security-traffic permit intra-interface":
            self.fw.hairpin = True
        elif line == "same-security-traffic permit inter-interface":
            self.fw.peers = True
        else:
            self.fw.skipped.append(f"{self.file} line {row}: {line[:60]}")

    def sub(self, row: int, w: list):
        kind, name = self.block
        if kind == "interface":
            if w[0] == "nameif":
                self.iface.name = w[1]
                self.fw.interfaces[w[1]] = self.iface
            elif w[0] == "security-level":
                self.iface.level = int(w[1])
            elif w[:2] == ["ip", "address"]:
                self.iface.address = ip(w[2])
                lo = ip(w[2]) & ip(w[3])
                self.iface.net = (lo, lo | (~ip(w[3]) & 0xFFFFFFFF))
        elif kind == "network":
            if w[0] == "host":
                self.nets[name].append((ip(w[1]), ip(w[1])))
            elif w[0] == "subnet":
                self.nets[name].append(masked(w[1], w[2]))
            elif w[0] == "range":
                self.nets[name].append((ip(w[1]), ip(w[2])))
            elif w[0] in ("network-object", "group-object"):
                more = self.address(iter(w[1:]), row) if w[0] == "network-object" else self.named(self.nets, w[1], row)
                self.grow(len(more), row)
                self.nets[name] += more
            elif w[0] != "description":
                self.fail(row, f"{w[0]!r} inside an object is not read")
        elif kind == "service":
            if w[0] in ("port-object", "service-object"):
                rest = w[1:] if w[0] == "port-object" else w[3:]
                self.services[name].append(self.port(rest))
            elif w[0] == "group-object":
                more = self.named(self.services, w[1], row)
                self.grow(len(more), row)
                self.services[name] += more
            elif w[0] != "description":
                self.fail(row, f"{w[0]!r} inside a service group is not read")
        elif kind == "time-range":
            if w[0] != "absolute" or "end" not in w:
                self.fail(row, "only 'absolute ... end HH:MM D MONTH YYYY' is read")
            _, day, month, year = w[w.index("end") + 1:][:4]
            self.fw.ends[name] = dt.date(int(year), MONTHS.index(month.lower()) + 1, int(day)).isoformat()

    @staticmethod
    def number(word: str) -> int:
        n = PORTS.get(word)
        n = int(word) if n is None else n
        if not 0 <= n <= 65535:
            raise ValueError
        return n

    def port(self, w: list) -> tuple[int, int]:
        if w[0] == "eq":
            return self.number(w[1]), self.number(w[1])
        if w[0] == "range":
            lo, hi = self.number(w[1]), self.number(w[2])
            if lo > hi:
                raise ValueError
            return lo, hi
        raise ValueError

    def address(self, words, row: int) -> list:
        w = next(words)
        if w in ("any", "any4"):
            return list(ANY)
        if w == "host":
            a = ip(next(words))
            return [(a, a)]
        if w in ("object", "object-group"):
            return list(self.named(self.nets, next(words), row))
        return [masked(w, next(words))]

    def ace(self, row: int, w: list, line: str):
        entries = self.fw.lists.setdefault(w[1], [])
        if w[2] == "remark":
            found = WAVE.search(line)
            added = ADDED.search(line)
            self.wave, self.added = int(found[1]) if found else 0, int(added[1]) if added else 0
            entries.append(Ace(line, row, None, self.wave, self.added))
            return
        words = iter(w[3:] if w[2] == "extended" else w[2:])
        action = next(words)
        if action not in ("permit", "deny"):
            self.fail(row, f"expected permit or deny, found {action[:20]!r}")
        proto = next(words)
        if proto not in ("ip", "tcp", "udp", "icmp"):
            self.fail(row, f"protocol {proto[:20]!r} is not read; use ip, tcp, udp or icmp")
        rest = list(words)
        group = ""
        if rest[0] == "user-group":
            group, rest = rest[1].replace("\\\\", "\\"), rest[2:]
        elif rest[0] == "user":
            self.fail(row, "single users are not read, only user-group")
        words = iter(rest)
        src, dst = self.address(words, row), self.address(words, row)
        rest = list(words)
        ports = ALL_PORTS
        if rest and rest[0] in ("eq", "range"):
            n = 2 if rest[0] == "eq" else 3
            ports, rest = (self.port(rest[:n]),), rest[n:]
        elif rest and rest[0] == "object-group":
            ports, rest = tuple(self.named(self.services, rest[1], row)), rest[2:]
        if ports != ALL_PORTS and proto not in ("tcp", "udp"):
            self.fail(row, f"ports need tcp or udp, not {proto}")
        self.rules += 1
        if self.rules > MAX_RULES:
            self.fail(row, f"at most {MAX_RULES} rules in one file in this demo")
        self.grow(len(src) + len(dst) + len(ports), row)
        log, until, active = False, "", True
        while rest:
            word = rest.pop(0)
            if word == "log":
                log = True
                while rest and rest[0] not in ("time-range", "inactive"):
                    log = rest.pop(0) != "disable" and log
            elif word == "time-range":
                name = rest.pop(0)
                if not self.fw.ends.get(name):
                    self.fail(row, f"time-range {name[:40]!r} has no end above this line")
                until = self.fw.ends[name]
            elif word == "inactive":
                active = False
            else:
                self.fail(row, f"{word[:40]!r} is not read here")
        rule = Rule(action == "permit", proto, tuple(src), tuple(dst), ports, group, log, until, active, self.wave, row, line, w[1])
        entries.append(Ace(line, row, rule, self.wave, self.added))
        self.wave = self.added = 0


def read(text: str, file: str) -> Asa:
    return Reader(text, file).read()


@functools.lru_cache(maxsize=8192)
def same(line: str) -> str:
    """What the ASA compares to refuse a second copy: named ports are numbers, and the log option does not count."""
    w = line.split()
    for k, word in enumerate(w):
        if w[k - 1] in ("eq", "range") or k > 1 and w[k - 2] == "range":
            w[k] = str(PORTS.get(word, word))
    return re.sub(r" log\b.*?(?= time-range | inactive$|$)", "", " ".join(w)).replace(" any4", " any")


def side(r: tuple[int, int]) -> str:
    """One address argument of an access list."""
    lo, hi = r
    if lo == hi:
        return f"host {show_range(r)}"
    net = show_range(r)
    if "/" not in net:
        raise InputError(f"{net} is not one network, so one rule cannot name it")
    size = int(net.split("/")[1])
    mask = (0xFFFFFFFF << (32 - size)) & 0xFFFFFFFF
    return f"{net.split('/')[0]} {show_range((mask, mask))}"


def write(name: str, proto: str, src, dst, ports: tuple[int, int], group: str = "", time_range: str = "") -> str:
    who = f"user-group {group.replace(chr(92), chr(92) * 2)} " if group else ""
    span = f"eq {ports[0]}" if ports[0] == ports[1] else f"range {ports[0]} {ports[1]}"
    tail = f" time-range {time_range}" if time_range else ""
    return f"access-list {name} extended permit {proto} {who}{side(src)} {side(dst)} {span} log{tail}"
