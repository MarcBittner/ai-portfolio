"""Reads FortiOS CLI text by running it: edit, set, append, unset, move and delete do what they do on the device.

The same interpreter reads the running config and later runs the proposed change on it.
"""

import ipaddress
import re
from collections import OrderedDict

ANY = (0, 2**32 - 1)
# Services that ship with the device: (protocol, first port, last port)
BUILTIN = {
    "ALL": [("any", 0, 65535)], "ALL_TCP": [("tcp", 1, 65535)], "ALL_UDP": [("udp", 1, 65535)], "ALL_ICMP": [],
    "PING": [], "HTTP": [("tcp", 80, 80)], "HTTPS": [("tcp", 443, 443)], "SSH": [("tcp", 22, 22)],
    "TELNET": [("tcp", 23, 23)], "FTP": [("tcp", 21, 21)], "SMTP": [("tcp", 25, 25)], "SMTPS": [("tcp", 465, 465)],
    "DNS": [("tcp", 53, 53), ("udp", 53, 53)], "NTP": [("tcp", 123, 123), ("udp", 123, 123)],
    "DHCP": [("udp", 67, 68)], "KERBEROS": [("tcp", 88, 88), ("tcp", 464, 464), ("udp", 88, 88), ("udp", 464, 464)],
    "LDAP": [("tcp", 389, 389)], "LDAP_UDP": [("udp", 389, 389)], "SMB": [("tcp", 445, 445)],
    "SAMBA": [("tcp", 139, 139)], "DCE-RPC": [("tcp", 135, 135), ("udp", 135, 135)], "RDP": [("tcp", 3389, 3389)],
    "VNC": [("tcp", 5900, 5900)], "SNMP": [("tcp", 161, 162), ("udp", 161, 162)], "SYSLOG": [("udp", 514, 514)],
    "MS-SQL": [("tcp", 1433, 1434)], "MYSQL": [("tcp", 3306, 3306)], "NFS": [("tcp", 111, 111), ("tcp", 2049, 2049)],
}
# Policy settings that decide who matches but that this reader cannot judge.
CONDITIONS = ("groups", "users", "fsso-groups", "internet-service", "internet-service-src", "srcaddr-negate",
              "dstaddr-negate", "service-negate", "geoip-match", "ztna-status", "application-list-match")


class ConfigError(ValueError):
    pass


def ip_range(text: str) -> tuple[int, int]:
    """'10.0.0.1', '10.0.0.0/24' or '10.0.0.4-10.0.0.9' as first and last address."""
    try:
        if "-" in text:
            lo, hi = (int(ipaddress.IPv4Address(x.strip())) for x in text.split("-", 1))
        else:
            net = ipaddress.IPv4Network(text.strip(), strict=False)
            lo, hi = int(net[0]), int(net[-1])
    except ValueError:
        raise ConfigError(f"{text!r} is not an IPv4 address, network or range") from None
    if lo > hi:
        raise ConfigError(f"{text!r} runs backwards")
    return lo, hi


def _statements(text: str):
    """(line number, words). A quoted value may run over several lines."""
    held, start, is_open = [], 0, False
    for n, line in enumerate(text.replace("\r\n", "\n").split("\n"), 1):
        if not held:
            if line.lstrip().startswith("#") or not line.strip():
                continue
            start = n
        held.append(line)
        is_open ^= len(re.findall(r'(?<!\\)"', line)) % 2 == 1
        if is_open:
            continue
        words = [re.sub(r"\\(.)", r"\1", m[1]) if m[1] is not None else m[0]
                 for m in re.finditer(r'"((?:\\.|[^"\\])*)"|[^\s"]+', "\n".join(held), re.DOTALL)]
        held = []
        yield start, words
    if held:
        raise ConfigError(f"line {start}: a quoted value is not closed")


class Config:
    def __init__(self):
        self._tables: OrderedDict[str, OrderedDict] = OrderedDict()

    @property
    def tables(self) -> OrderedDict:
        return OrderedDict((k, v) for k, v in self._tables.items() if v)

    def table(self, name: str) -> OrderedDict:
        return self._tables.get(name, OrderedDict())

    def run(self, text: str) -> "Config":
        stack: list[tuple[str, OrderedDict]] = []          # ("table" | "entry", content)
        n = 0
        for n, words in _statements(text):
            word, rest = words[0], words[1:]
            kind, here = stack[-1] if stack else ("root", self._tables)

            def fail(why, n=n):
                raise ConfigError(f"line {n}: {why}")

            if word == "config":
                if not rest:
                    fail("config needs a name")
                name = " ".join(rest)
                if name in ("vdom", "global"):
                    fail("this reader takes the config of one VDOM, without the VDOM wrapper")
                if kind == "table":
                    fail(f"config {name} needs an edit before it")
                stack.append(("table", here.setdefault(name, OrderedDict())))
            elif not stack:
                fail(f"{word[:30]!r} outside of a config block; is this a FortiOS config?")
            elif word == "edit":
                if kind != "table" or len(rest) != 1:
                    fail("edit needs one name inside a config block")
                key = rest[0]
                if key == "0":
                    key = str(max((int(k) for k in here if k.isdigit()), default=0) + 1)
                stack.append(("entry", here.setdefault(key, OrderedDict())))
            elif word in ("set", "append"):
                if not rest or (len(rest) < 2 and word == "append"):
                    fail(f"{word} needs a setting and a value")
                target = here if kind == "entry" else here.setdefault("_", OrderedDict())
                target[rest[0]] = (target.get(rest[0], []) if word == "append" else []) + rest[1:]
            elif word == "unset":
                target = here if kind == "entry" else here.get("_", {})
                target.pop(rest[0] if rest else "", None)
            elif word == "delete":
                if kind != "table" or len(rest) != 1 or rest[0] not in here:
                    fail(f"there is no {' '.join(rest) or 'entry'} to delete")
                del here[rest[0]]
            elif word == "move":
                if kind != "table" or len(rest) != 3 or rest[1] not in ("before", "after"):
                    fail("move reads: move 5 before 3")
                self._move(here, rest, fail)
            elif word == "next":
                if kind != "entry":
                    fail("next without edit")
                stack.pop()
            elif word == "end":
                if kind == "entry":
                    stack.pop()
                stack.pop()
            else:
                fail(f"{word[:30]!r} is not a command this reader knows")
        if stack:
            raise ConfigError(f"the text stops after line {n} inside a block: an end is missing")
        return self

    @staticmethod
    def _move(table, rest, fail):
        what, where, anchor = rest
        for k in (what, anchor):
            if k not in table:
                fail(f"there is no {k} to move")
        item = table.pop(what)
        rows = list(table.items())
        at = [k for k, _ in rows].index(anchor) + (where == "after")
        rows.insert(at, (what, item))
        table.clear()
        table.update(rows)


class Firewall:
    """The policies of a config, ready to answer: may this traffic pass?"""

    def __init__(self, config: Config):
        self.config = config
        self.warnings: list[str] = []
        self.interfaces: dict[str, tuple[int, int]] = {}
        for name, e in config.table("system interface").items():
            words = e.get("ip", [])
            if words and not words[0].startswith("0.0.0.0"):
                self.interfaces[name] = ip_range("/".join(words[:2]))
        self.zones = {name: e.get("interface", []) for name, e in config.table("system zone").items()}
        self.addresses = {"all": [ANY]}
        for name, e in config.table("firewall address").items():
            self.addresses[name] = self._address(name, e)
        for name in [*config.table("firewall vip"), *config.table("firewall vipgrp")]:
            self.addresses[name] = None                      # a port forward: NAT is not read
        self.services = {name: list(rows) for name, rows in BUILTIN.items()}
        for name, e in config.table("firewall service custom").items():
            self.services[name] = self._service(name, e)
        self.policies = [self._policy(k, e) for k, e in config.table("firewall policy").items()]
        self._between: dict[tuple, list] = {}
        self._homes: dict[tuple, str | None] = {}

    @staticmethod
    def _address(name, e):
        kind = e.get("type", ["ipmask"])[0]
        if kind == "iprange":
            return [ip_range(f"{e.get('start-ip', ['?'])[0]}-{e.get('end-ip', ['?'])[0]}")]
        if kind == "ipmask":
            words = e.get("subnet", ["0.0.0.0", "0.0.0.0"])
            try:
                return [ip_range("/".join(words[:2]))]
            except ConfigError as bad:
                raise ConfigError(f"address {name}: {bad}") from None
        return None                                          # a name or a country: unknown to this reader

    @staticmethod
    def _service(name, e):
        rows = []
        for proto in ("tcp", "udp"):
            for part in e.get(f"{proto}-portrange", []):
                m = re.fullmatch(r"(\d+)(?:-(\d+))?(?::.*)?", part)
                if not m:
                    raise ConfigError(f"service {name}: cannot read port range {part!r}")
                rows.append((proto, int(m[1]), int(m[2] or m[1])))
        if e.get("protocol", [""])[0] == "IP" and not rows:
            return [("any", 0, 65535)]
        return rows

    def _expand(self, name, objects, groups, what, seen=()):
        if name in objects:
            return [objects[name]]
        entry = self.config.table(groups).get(name)
        if entry is None:
            raise ConfigError(f"{what} {name!r} is used in a policy but not defined in the config")
        if name in seen:
            raise ConfigError(f"group {name!r} contains itself")
        return [x for m in entry.get("member", []) for x in self._expand(m, objects, groups, what, (*seen, name))]

    def _policy(self, key, e):
        doubt = [c for c in CONDITIONS if c in e and e[c] not in (["disable"], [])]
        if e.get("schedule", ["always"]) != ["always"]:
            doubt.append("schedule " + " ".join(e["schedule"]))
        src, dst, service = [], [], []
        for field, out in (("srcaddr", src), ("dstaddr", dst)):
            for name in e.get(field, []):
                for part in self._expand(name, self.addresses, "firewall addrgrp", "address"):
                    if part is None:
                        doubt.append(f"address {name}")
                    else:
                        out += part
        for name in e.get("service", []):
            for part in self._expand(name, self.services, "firewall service group", "service"):
                service += part
        enabled = e.get("status", ["enable"]) != ["disable"]
        if doubt and enabled:
            self.warnings.append(f"Policy {key} depends on {', '.join(doubt)}, which this page cannot judge. It counts "
                                 "as open for the malware and as not proven for the plant.")
        return {"id": int(key) if key.isdigit() else key, "name": " ".join(e.get("name", [])), "enabled": enabled,
                "accept": e.get("action", ["deny"]) == ["accept"], "doubt": bool(doubt), "src": src, "dst": dst,
                "service": service, "srcintf": self._ports(e.get("srcintf", [])),
                "dstintf": self._ports(e.get("dstintf", []))}

    def _ports(self, names):
        out = set()
        for n in names:
            out |= set(self.zones.get(n, [n]))
        return out

    def interface(self, where: tuple[int, int]) -> str | None:
        if where not in self._homes:
            hits = [(hi - lo, name) for name, (lo, hi) in self.interfaces.items() if lo <= where[0] and where[1] <= hi]
            self._homes[where] = min(hits)[1] if hits else None
        return self._homes[where]

    def _crossing(self, src, dst) -> list[dict]:
        pair = self.interface(src), self.interface(dst)
        if pair not in self._between:
            self._between[pair] = [p for p in self.policies if p["enabled"] and all(
                "any" in p[side] or name in p[side] for side, name in zip(("srcintf", "dstintf"), pair, strict=True))]
        return self._between[pair]

    @staticmethod
    def matches(policy, src, dst, proto, port) -> str:
        """'yes' for all of this traffic, 'part' for some of it or when a condition cannot be judged, else 'no'."""
        if not any(p in ("any", proto) and lo <= port <= hi for p, lo, hi in policy["service"]):
            return "no"
        full = not policy["doubt"]
        for rows, (lo, hi) in ((policy["src"], src), (policy["dst"], dst)):
            if any(a <= lo and hi <= b for a, b in rows):
                continue
            if any(a <= hi and lo <= b for a, b in rows):
                full = False
            elif not policy["doubt"]:
                return "no"
        return "yes" if full else "part"

    def decide(self, src, dst, proto, port) -> tuple[str, int | None]:
        """First match, for traffic that has to pass as a whole."""
        for p in self._crossing(src, dst):
            hit = self.matches(p, src, dst, proto, port)
            if hit == "yes":
                return ("accept" if p["accept"] else "deny"), p["id"]
            if hit == "part":
                return "unclear", p["id"]
        return "deny", None

    def openings(self, src, dst, proto, port) -> list[int]:
        """Every policy that lets some of this traffic through; a doubtful one counts as open."""
        out = []
        for p in self._crossing(src, dst):
            hit = self.matches(p, src, dst, proto, port)
            if hit != "no" and p["accept"]:
                out.append(p["id"])
            if hit == "yes":
                break
        return out
