"""A small Cisco IOS: one interpreter reads the saved configuration and rehearses proposed lines on it."""
import re
from dataclasses import dataclass, field
from ipaddress import AddressValueError, IPv4Address, IPv4Network, NetmaskValueError

ALL_VLANS = frozenset(range(1, 4095))
MAX_LINES = 200
MAX_LINE = 500  # IOS itself takes 254 characters
NO_LINK = ("notconnect", "inactive", "suspended", "sfpAbsent", "xcvrAbsent")
KINDS = {"gi": "GigabitEthernet", "fa": "FastEthernet", "te": "TenGigabitEthernet", "tw": "TwentyFiveGigE",
         "fo": "FortyGigabitEthernet", "hu": "HundredGigE", "po": "Port-channel", "vl": "Vlan", "lo": "Loopback",
         "et": "Ethernet", "ap": "AppGigabitEthernet"}
SHORT = {"gi": "Gi", "fa": "Fa", "te": "Te", "tw": "Twe", "fo": "Fo", "hu": "Hu", "po": "Po", "vl": "Vlan", "lo": "Lo",
         "et": "Eth", "ap": "Ap"}
SERVICES = {"www": 80, "domain": 53, "bootps": 67, "bootpc": 68, "smtp": 25, "ftp": 21, "ftp-data": 20, "telnet": 23,
            "ntp": 123, "snmp": 161, "snmptrap": 162, "syslog": 514, "tftp": 69, "pop3": 110, "lpd": 515, "ldap": 389,
            "netbios-ns": 137, "netbios-dgm": 138, "netbios-ss": 139, "tacacs": 49, "isakmp": 500}
# These change nothing this tool judges. Anything else it does not know is an error in a proposed change.
HARMLESS = re.compile(r"^(no )?(description|name|speed|duplex|remark|logging|power inline)\b", re.IGNORECASE)
SESSION = re.compile(r"^(end|exit|conf(igure)?( t(erminal)?)?|en(able)?|wr(ite)?( mem(ory)?)?|copy run\S* start\S*|!.*)$", re.IGNORECASE)


class Rejected(Exception):
    """The switch, or this tool, would not take the line."""


class Note(Exception):
    """The line is accepted but does something the engineer should know."""


@dataclass(frozen=True)
class Ref:
    file: str
    line: int
    text: str


@dataclass(frozen=True)
class Packet:
    proto: str
    src: int
    sport: int
    dst: int
    dport: int
    established: bool = False

    @classmethod
    def of(cls, proto, src, sport, dst, dport, established=False):
        return cls(proto, int(IPv4Address(src)), sport, int(IPv4Address(dst)), dport, established)


@dataclass
class Ace:
    action: str
    proto: str
    src: tuple[int, int]
    sport: tuple | None
    dst: tuple[int, int]
    dport: tuple | None
    established: bool
    text: str
    seq: int = 0
    ref: Ref | None = field(default=None, compare=False)

    def matches(self, p: Packet) -> bool:
        def host(want, have):
            return (want[0] | want[1]) == (have | want[1])

        def port(want, have):
            if want is None:
                return True
            op, a, b = want
            return {"eq": have == a, "neq": have != a, "gt": have > a, "lt": have < a, "range": a <= have <= b}[op]

        if self.proto not in ("ip", p.proto) or (self.established and not p.established):
            return False
        return host(self.src, p.src) and host(self.dst, p.dst) and port(self.sport, p.sport) and port(self.dport, p.dport)


@dataclass
class Acl:
    name: str
    entries: list[Ace] = field(default_factory=list)
    unread: list[Ref] = field(default_factory=list, compare=False)
    standard: bool = False

    def first(self, p: Packet) -> Ace | None:
        return next((e for e in self.entries if e.matches(p)), None)


@dataclass
class Interface:
    name: str
    mode: str = "access"
    access: int = 1
    voice: int | None = None
    native: int = 1
    allowed: frozenset = ALL_VLANS
    admin: bool = True
    status: str = "connected"
    ip: tuple[str, str] | None = None
    helpers: list[str] = field(default_factory=list)
    acl_in: str | None = None
    acl_out: str | None = None
    channel: str | None = None
    link: str = field(default="connected", compare=False)
    refs: dict[str, Ref] = field(default_factory=dict, compare=False)

    @property
    def up(self) -> bool:
        return self.admin and self.status in ("connected", "monitoring")

    @property
    def network(self) -> IPv4Network | None:
        return IPv4Network(f"{self.ip[0]}/{self.ip[1]}", strict=False) if self.ip else None

    def carries(self, vlan: int) -> bool:
        return vlan in self.allowed if self.mode == "trunk" else vlan == self.access

    def ref(self, *keys) -> Ref | None:
        return next((self.refs[k] for k in keys if k in self.refs), None)


@dataclass
class Switch:
    name: str
    file: str = ""
    interfaces: dict[str, Interface] = field(default_factory=dict)
    vlans: set[int] = field(default_factory=set)
    acls: dict[str, Acl] = field(default_factory=dict)
    routes: list[tuple[str, str, str]] = field(default_factory=list)
    routing: bool = False
    neighbours: list[tuple[str, str, str]] = field(default_factory=list)
    macs: list[tuple[int, str, str]] = field(default_factory=list)
    vlan_names: dict[int, str] = field(default_factory=dict, compare=False)
    unread: list[Ref] = field(default_factory=list, compare=False)
    refs: dict[str, Ref] = field(default_factory=dict, compare=False)

    def knows(self, vlan: int) -> bool:
        # A switch in VTP server mode does not print its VLANs, so an empty list proves nothing.
        return vlan == 1 or not self.vlans or vlan in self.vlans

    def config_of(self, port: Interface) -> Interface:
        return self.interfaces.get(port.channel, port) if port.channel else port


def port_name(text: str) -> str:
    m = re.fullmatch(r"([A-Za-z-]+)\s*(\d+(?:/\d+)*)", text.strip())
    kind = m and m[1].lower()[:2]
    if not m or kind not in KINDS:
        raise Rejected(f"“{text.strip()}” is not an interface name.")
    return SHORT[kind] + m[2]


def long_name(short: str) -> str:
    m = re.fullmatch(r"([A-Za-z]+)([\d/]+)", short)
    return KINDS[m[1].lower()[:2]] + m[2]


def vlan_list(text: str) -> frozenset:
    out = set()
    for part in text.split(","):
        m = re.fullmatch(r"(\d{1,4})(?:-(\d{1,4}))?", part)
        if not m:
            raise Rejected(f"“{text}” is not a VLAN list.")
        a, b = int(m[1]), int(m[2] or m[1])
        if not 1 <= a <= b <= 4094:
            raise Rejected(f"“{part}” is not a valid VLAN range. VLANs run from 1 to 4094.")
        out |= set(range(a, b + 1))
    return frozenset(out)


def show_vlans(vlans) -> str:
    if len(vlans) == 4094:
        return "all"
    out, run = [], []
    for v in sorted(vlans) + [None]:
        if run and (v is None or v != run[-1] + 1):
            out += [str(run[0])] if len(run) == 1 else [f"{run[0]}-{run[-1]}"] if len(run) > 2 else map(str, run)
            run = []
        if v is not None:
            run.append(v)
    return ",".join(out) or "none"


def address(text: str) -> str:
    try:
        return str(IPv4Address(text))
    except AddressValueError:
        raise Rejected(f"“{text}” is not an IPv4 address.") from None


def parse_ace(words: list[str], standard=False) -> Ace:
    text, w = " ".join(words), list(words)

    def take(what):
        if not w:
            raise Rejected(f"The entry ends where {what} is expected.")
        return w.pop(0)

    def host():
        a = take("an address")
        if a == "any":
            return 0, 0xFFFFFFFF
        if a == "host":
            return int(IPv4Address(address(take("an address")))), 0
        if standard and not (w and w[0][0].isdecimal()):
            return int(IPv4Address(address(a))), 0
        return int(IPv4Address(address(a))), int(IPv4Address(address(take("a wildcard mask"))))

    def number():
        p = take("a port")
        if p in SERVICES:
            return SERVICES[p]
        if not p.isdecimal() or int(p) > 65535:
            raise Rejected(f"The port “{p}” is not known here. Write its number.")
        return int(p)

    def port():
        if proto not in ("tcp", "udp") or not w or w[0] not in ("eq", "neq", "gt", "lt", "range"):
            return None
        op = w.pop(0)
        a = number()
        return op, a, number() if op == "range" else a

    action = take("permit or deny")
    if action not in ("permit", "deny"):
        raise Rejected(f"An access list entry starts with permit or deny, not “{action}”.")
    proto = "ip" if standard else take("a protocol")
    if proto not in ("ip", "tcp", "udp", "icmp", "esp", "gre", "ahp", "ospf", "eigrp", "igmp", "pim"):
        raise Rejected(f"The protocol or object group “{proto}” is not read by this tool.")
    src, sport = host(), port()
    dst, dport = ((0, 0xFFFFFFFF), None) if standard else (host(), port())
    established = False
    while w:
        o = w.pop(0)
        if o == "established" and proto == "tcp":
            established = True
        elif proto == "icmp" and o not in ("time-range", "dscp"):
            continue
        elif o not in ("log", "log-input"):
            raise Rejected(f"The option “{o}” is not read by this tool.")
    return Ace(action, proto, src, sport, dst, dport, established, text)


class Session:
    """Walks through configuration lines the way a terminal session does."""

    def __init__(self, switch: Switch, live: bool):
        self.sw, self.live = switch, live
        self.ports: list[Interface] = []
        self.acl: Acl | None = None
        self.vlan = 0

    def leave(self):
        self.ports, self.acl, self.vlan = [], None, 0

    def run(self, line: str, ref: Ref | None):
        words = line.split()
        no = words[0].lower() == "no"
        words = words[no:]
        if not words:
            raise Rejected("“no” needs a command after it.")

        def rest(command: str, least=2):
            """The words after a command, which IOS lets you shorten: `sw tr al vl add 20`."""
            want = command.split()
            fits = len(words) >= len(want) and all(
                b.startswith(a.lower()) and len(a) >= min(least, len(b)) for a, b in zip(words, want))
            return words[len(want):] if fits else None

        if self.acl is not None and (words[0].isdecimal() or words[0].lower() in ("permit", "deny")):
            return self.entry(words, no, ref)
        if self.ports and self.interface(rest, no, ref):
            return None
        return self.top(line, words, rest, no, ref)

    def top(self, line, words, rest, no, ref):
        if (a := rest("interface", 3)) is not None and a:
            self.leave()
            self.ports = [self.open(n, no) for n in self.names(a)]
        elif (a := rest("vlan", 4)) is not None and len(a) == 1:
            self.leave()
            vlans = vlan_list(a[0])
            if no:
                if self.sw.vlans and not vlans & self.sw.vlans:
                    raise Note("That VLAN is not on this switch, so nothing changes.")
                self.sw.vlans -= vlans
            else:
                self.sw.vlans |= vlans
                self.vlan = min(vlans)
        elif (a := rest("ip access-list extended", 3) or rest("ip access-list standard", 3)) and len(a) == 1:
            self.leave()
            if no:
                if self.sw.acls.pop(a[0], None) is None:
                    raise Rejected(f"There is no access list {a[0]} on {self.sw.name}.")
            else:
                standard = "standard".startswith(words[2])
                self.acl = self.sw.acls.setdefault(a[0], Acl(a[0], standard=standard))
        elif (a := rest("access-list", 6)) and len(a) > 1 and a[0].isdecimal():
            self.leave()
            if no:
                raise Rejected("Use “ip access-list extended” to change a numbered list, so that one entry can be removed.")
            standard = int(a[0]) < 100 or 1300 <= int(a[0]) < 2000
            self.acl = self.sw.acls.setdefault(a[0], Acl(a[0], standard=standard))
            self.entry(a[1:], False, ref)
        elif (a := rest("ip route")) and len(a) >= 3:
            self.leave()
            try:
                IPv4Network(f"{address(a[0])}/{a[1]}")
            except (NetmaskValueError, ValueError):
                raise Rejected("The network and mask of this route do not fit together.") from None
            route = (a[0], a[1], address(a[2]))
            if no:
                if route not in self.sw.routes:
                    raise Rejected("This route is not in the configuration.")
                self.sw.routes.remove(route)
            elif route not in self.sw.routes:
                self.sw.routes.append(route)
                self.keep(self.sw.refs, f"route {a[0]}", ref)
        elif rest("ip routing") == []:
            self.sw.routing = not no
        elif self.vlan and not no and (a := rest("name")):
            self.sw.vlan_names[self.vlan] = a[0]
        elif self.live and SESSION.match(line):
            if line.lower().startswith(("end", "exit")):
                self.leave()
        elif self.live and HARMLESS.match(line):
            pass
        else:
            raise Rejected("This line is not read by this tool, so its effect was not tested.")

    def names(self, words) -> list[str]:
        if not "range".startswith(words[0]) or len(words[0]) < 3:
            return [port_name(" ".join(words))]
        out = []
        for part in " ".join(words[1:]).split(","):
            m = re.fullmatch(r"\s*([A-Za-z-]+\s*(?:\d+/)*)(\d+)(?:\s*-\s*(\d+))?\s*", part)
            if not m or int(m[3] or m[2]) - int(m[2]) not in range(100):
                raise Rejected(f"“{part.strip()}” is not an interface range.")
            out += [port_name(f"{m[1]}{n}") for n in range(int(m[2]), int(m[3] or m[2]) + 1)]
        return out

    def open(self, name: str, no: bool) -> Interface:
        found = self.sw.interfaces.get(name)
        if no and self.live:
            raise Rejected("Removing an interface is not tested here.")
        if not found:
            if self.live and not name.startswith("Vlan"):
                raise Rejected(f"{self.sw.name} has no interface {name}.")
            found = self.sw.interfaces[name] = Interface(name)
        return found

    def keep(self, refs: dict, key: str, ref: Ref | None):
        # A rehearsed line has no place in the files, and the old place no longer holds.
        if ref:
            refs[key] = ref
        else:
            refs.pop(key, None)

    def interface(self, rest, no, ref) -> bool:
        """Runs one interface command on every selected port. False when it is not an interface command."""
        notes = []

        def each(key, change):
            for p in self.ports:
                try:
                    change(p)
                except Note as n:
                    notes.append(str(n))
                self.keep(p.refs, key, ref)
            if notes:
                raise Note(" ".join(dict.fromkeys(notes)))
            return True

        def put(**values):
            return each(next(iter(values)), lambda p: [setattr(p, k, v) for k, v in values.items()])

        if rest("shutdown", 3) == []:
            return each("admin", self.bring_up if no else self.take_down)
        if (a := rest("switchport mode")) is not None and (no or len(a) == 1):
            mode = "access" if no else a[0]
            full = next((m for m in ("access", "trunk") if m.startswith(mode)), None)
            if not full:
                raise Rejected(f"The mode “{mode}” is not read by this tool. Use access or trunk.")
            return put(mode=full)
        if (a := rest("switchport trunk allowed vlan")) is not None:
            return each("allowed", lambda p: self.allow(p, a, no))
        if (a := rest("switchport trunk native vlan")) is not None:
            return put(native=1 if no else self.one_vlan(a))
        for key, command in (("access", "switchport access vlan"), ("voice", "switchport voice vlan")):
            if (a := rest(command)) is not None:
                if no:
                    return put(**{key: 1 if key == "access" else None})
                vlan = self.one_vlan(a)
                put(**{key: vlan})
                if self.live and not self.sw.knows(vlan):
                    self.sw.vlans.add(vlan)
                    raise Note(f"VLAN {vlan} was not on {self.sw.name}. The switch creates it.")
                return True
        if (a := rest("ip address")) is not None:
            if no:
                return put(ip=None)
            if len(a) != 2:
                raise Rejected("Only “ip address <address> <mask>” is read by this tool.")
            try:
                IPv4Network(f"{address(a[0])}/{a[1]}", strict=False)
            except (NetmaskValueError, ValueError):
                raise Rejected(f"“{a[1]}” is not a subnet mask.") from None
            return put(ip=(a[0], a[1]))
        if (a := rest("ip helper-address", 2)) is not None:
            return each("helpers", lambda p: self.helper(p, a, no))
        if (a := rest("ip access-group", 3)) is not None:
            return self.group(a, no, each)
        if (a := rest("channel-group", 3)) and not no and not self.live:
            return put(channel=f"Po{a[0]}")
        return rest("switchport", 6) == [] and not no and not self.live

    def one_vlan(self, a) -> int:
        if len(a) != 1 or len(v := vlan_list(a[0])) != 1:
            raise Rejected("One VLAN number is expected here.")
        return next(iter(v))

    def bring_up(self, p: Interface):
        if p.admin and p.status == "err-disabled":
            raise Note(f"{p.name} is err-disabled, not shut down. It needs “shutdown” first, then “no shutdown”.")
        if not p.admin:
            p.admin, p.status = True, p.link if p.link in NO_LINK else "connected"
            if p.link in NO_LINK:
                raise Note(f"{p.name} is open, but it had no link before. A command does not mend a cable.")

    def take_down(self, p: Interface):
        if p.admin:
            p.link = p.status
        p.admin, p.status = False, "disabled"

    def allow(self, p: Interface, a: list[str], no: bool):
        if no or a == ["all"]:
            p.allowed = ALL_VLANS
        elif a == ["none"]:
            p.allowed = frozenset()
        elif len(a) == 1:
            p.allowed = vlan_list(a[0])
        elif len(a) == 2 and a[0] in ("add", "remove", "except"):
            v = vlan_list(a[1])
            p.allowed = {"add": p.allowed | v, "remove": p.allowed - v, "except": ALL_VLANS - v}[a[0]]
        else:
            raise Rejected("Expected a VLAN list, or add, remove, except, all or none before it.")
        if self.live and p.mode != "trunk":
            raise Note(f"{p.name} is not a trunk, so the list has no effect until it is one.")

    def helper(self, p: Interface, a: list[str], no: bool):
        if no and not a:
            p.helpers = []
        elif len(a) != 1:
            raise Rejected("Only “ip helper-address <address>” is read by this tool.")
        elif no:
            if address(a[0]) not in p.helpers:
                raise Note(f"{p.name} has no helper address {a[0]}, so nothing changes.")
            p.helpers = [h for h in p.helpers if h != a[0]]
        elif address(a[0]) not in p.helpers:
            p.helpers = p.helpers + [a[0]]

    def group(self, a, no, each):
        if len(a) == 1 and no and a[0] in ("in", "out"):
            a = ["", a[0]]
        if len(a) != 2 or a[1] not in ("in", "out"):
            raise Rejected("Expected “ip access-group <name> in” or “out”.")
        side = f"acl_{a[1]}"

        def change(p):
            if no and a[0] and getattr(p, side) != a[0]:
                raise Note(f"{a[0]} is not set on {p.name}, so nothing changes.")
            setattr(p, side, None if no else a[0])
            if not no and self.live and a[0] not in self.sw.acls:
                raise Note(f"There is no access list {a[0]}. Until it exists, everything is let through.")
        return each(side, change)

    def entry(self, words, no, ref):
        acl, words = self.acl, [w.lower() for w in words]
        seq = int(words.pop(0)) if words[0].isdecimal() else None
        if no and not words:
            if not any(e.seq == seq for e in acl.entries):
                raise Rejected(f"{acl.name} has no entry {seq}.")
            acl.entries = [e for e in acl.entries if e.seq != seq]
            return
        try:
            new = parse_ace(words, acl.standard)
        except Rejected as e:
            if self.live:
                raise
            acl.unread.append(Ref(ref.file, ref.line, str(e)))
            return

        def same(e):
            return (e.action, e.proto, e.src, e.sport, e.dst, e.dport, e.established) == (
                new.action, new.proto, new.src, new.sport, new.dst, new.dport, new.established)

        twin = next((e for e in acl.entries if same(e)), None)
        if no:
            if not twin or seq not in (None, twin.seq):
                raise Rejected(f"{acl.name} has no such entry.")
            acl.entries.remove(twin)
            return
        if any(e.seq == seq for e in acl.entries) and not (twin and twin.seq == seq):
            raise Rejected(f"Entry {seq} of {acl.name} is taken. The switch answers “% Duplicate sequence number”.")
        if twin:
            raise Note(f"{acl.name} already has this entry as number {twin.seq}, so the switch changes nothing. "
                       f"Remove {twin.seq} first to move it.")
        new.seq, new.ref = seq or (max((e.seq for e in acl.entries), default=0) + 10), ref
        acl.entries = sorted([*acl.entries, new], key=lambda e: e.seq)


def read_config(name: str, lines: list[tuple[int, str]], file: str) -> Switch:
    """Reads a saved configuration. Lines this tool does not know are kept in `unread`, not dropped."""
    sw = Switch(name, file)
    s = Session(sw, live=False)
    skipping = False
    for number, raw in lines:
        line = raw.strip()
        if not line or line.startswith("!"):
            continue
        indented = raw[0] in " \t"
        if indented and skipping:
            continue
        if not indented and not (s.acl and s.acl.name in line):
            s.leave()
        ref = Ref(file, number, line)
        try:
            s.run(line, ref)
            skipping = False
        except Note:
            skipping = False
        except Rejected:
            skipping = not indented and not (s.ports or s.acl or s.vlan)
            sw.unread.append(ref)
    return sw


def apply(sw: Switch, text: str) -> list[dict]:
    """Types the lines on the switch. Returns what the engineer would be told about each."""
    s, out = Session(sw, live=True), []
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    if len(lines) > MAX_LINES:
        return [{"text": lines[0], "level": "error", "message": f"A change can hold {MAX_LINES} lines at most."}]
    for line in lines:
        if len(line) > MAX_LINE:
            out.append({"text": line[:60], "level": "error", "message": f"A line can hold {MAX_LINE} characters at most."})
            continue
        try:
            s.run(line, None)
            out.append({"text": line, "level": "ok", "message": ""})
        except Note as e:
            level = "note" if "creates it" in str(e) else "warning"
            out.append({"text": line, "level": level, "message": str(e)})
        except Rejected as e:
            out.append({"text": line, "level": "error", "message": str(e)})
    return out


def undo_port(was: Interface, now: Interface) -> list[str]:
    lines = []

    def back(key, command, value):
        if getattr(was, key) != getattr(now, key):
            lines.append(f" {command} {value}" if value is not None else f" no {command}")

    back("mode", "switchport mode", was.mode)
    back("allowed", "switchport trunk allowed vlan", show_vlans(was.allowed))
    back("native", "switchport trunk native vlan", was.native)
    back("access", "switchport access vlan", was.access)
    back("voice", "switchport voice vlan", was.voice)
    back("ip", "ip address", " ".join(was.ip) if was.ip else None)
    for side in ("in", "out"):
        a, b = getattr(was, f"acl_{side}"), getattr(now, f"acl_{side}")
        if a != b:
            lines.append(f" ip access-group {a} {side}" if a else f" no ip access-group {b} {side}")
    if was.helpers != now.helpers:
        lines += [f" no ip helper-address {h}" for h in now.helpers]
        lines += [f" ip helper-address {h}" for h in was.helpers]
    if was.admin != now.admin:
        lines.append(" no shutdown" if was.admin else " shutdown")
    return lines


def undo(old: Switch, new: Switch) -> list[str]:
    """The lines that take `new` back to `old`."""
    out: list[str] = []
    for name, was in old.acls.items():
        now = new.acls.get(name)
        if now == was:
            continue
        have = now.entries if now else []
        out.append(f"ip access-list {'standard' if was.standard else 'extended'} {name}")
        out += [f" no {e.seq}" for e in have if e not in was.entries]
        out += [f" {e.seq} {e.text}" for e in was.entries if e not in have]
    for name, now in new.interfaces.items():
        if lines := undo_port(old.interfaces.get(name) or Interface(name), now):
            out += [f"interface {long_name(name)}", *lines]
    out += [f"no ip access-list {'standard' if new.acls[n].standard else 'extended'} {n}" for n in new.acls
            if n not in old.acls]
    out += [f"vlan {v}" for v in sorted(old.vlans - new.vlans)] + [f"no vlan {v}" for v in sorted(new.vlans - old.vlans)]
    out += [f"no ip route {' '.join(r)}" for r in new.routes if r not in old.routes]
    out += [f"ip route {' '.join(r)}" for r in old.routes if r not in new.routes]
    if old.routing != new.routing:
        out.append("ip routing" if old.routing else "no ip routing")
    return out
