"""Read the exports a Windows and network team can make in a few minutes. Secrets in them are never passed on."""

import csv
import io
import ipaddress
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass, field

from .names import Record


class Unreadable(ValueError):
    """The file is not what its slot expects. The message is shown to the reader."""


DAY = 86400
NEVER = 3650 * DAY  # Windows writes an unlimited lease as some 29,000 years
OPTION = {
    "3": "gateway", "4": "time server", "6": "DNS servers", "42": "NTP servers", "44": "WINS servers",
    "66": "boot server", "150": "phone boot server",
}


def _xml(text: str) -> ET.Element:
    if re.search(r"<!(DOCTYPE|ENTITY)", text, re.IGNORECASE):
        raise Unreadable("This XML declares a DOCTYPE. No export from Windows does, so it was not read.")
    body = re.sub(r"^\s*<\?xml[^>]*\?>", "", text.lstrip("\ufeff"))
    try:
        return ET.fromstring(body)
    except ET.ParseError as error:
        raise Unreadable(f"This is not complete XML: {error}.") from None


def _tag(node: ET.Element) -> str:
    return node.tag.rsplit("}", 1)[-1]


def _child(node: ET.Element | None, *path: str) -> ET.Element | None:
    for name in path:
        node = next((c for c in node if _tag(c) == name), None) if node is not None else None
    return node


def _children(node: ET.Element | None, name: str) -> list[ET.Element]:
    return [c for c in node if _tag(c) == name] if node is not None else []


def _text(node: ET.Element | None, *path: str) -> str:
    found = _child(node, *path)
    return (found.text or "").strip() if found is not None else ""


@dataclass(frozen=True)
class Option:
    id: str
    values: tuple[str, ...]


@dataclass(frozen=True)
class Scope:
    id: str
    name: str
    active: bool
    lease: int
    options: tuple[Option, ...]
    reservations: tuple[tuple[str, tuple[Option, ...]], ...] = ()


@dataclass(frozen=True)
class Dhcp:
    options: tuple[Option, ...]
    scopes: tuple[Scope, ...]


def lease_seconds(text: str) -> int:
    """8.00:00:00 is eight days, 02:00:00 is two hours."""
    m = re.fullmatch(r"(?:(\d{1,9})\.)?(\d{1,2}):(\d{2}):(\d{2})(?:\.\d+)?", text)
    if not m:
        raise Unreadable(f'The lease time "{text[:40]}" is not in the form days.hours:minutes:seconds.')
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * DAY + h * 3600 + mi * 60 + s


def dhcp(text: str) -> Dhcp:
    root = _xml(text)
    v4 = _child(root, "IPv4")
    if _tag(root) != "DHCPServer" or v4 is None:
        raise Unreadable("This is not a DHCP server export: <DHCPServer> with an <IPv4> part is missing.")

    def options(node: ET.Element | None) -> tuple[Option, ...]:
        return tuple(
            Option(_text(o, "OptionId"), tuple((v.text or "").strip() for v in _children(o, "Value")))
            for o in _children(_child(node, "OptionValues"), "OptionValue")
        )

    scopes = []
    for s in _children(_child(v4, "Scopes"), "Scope"):
        held = _children(_child(s, "Reservations"), "Reservation")
        scopes.append(
            Scope(
                _text(s, "ScopeId"),
                _text(s, "Name") or _text(s, "ScopeId"),
                _text(s, "State").lower() != "inactive",
                lease_seconds(_text(s, "LeaseDuration")),
                options(s),
                tuple((_text(r, "Name") or _text(r, "IPAddress"), options(r)) for r in held),
            )
        )
    return Dhcp(options(v4), tuple(scopes))


@dataclass(frozen=True)
class Setting:
    policy: str
    area: str
    label: str
    value: str
    user: bool
    linked: bool


def gpo(text: str) -> list[Setting]:
    root = _xml(text)
    policies = [root] if _tag(root) == "GPO" else _children(root, "GPO")
    if not policies:
        raise Unreadable("This is not a Group Policy report: no <GPO> was found in it.")
    out = []
    for policy in policies:
        name = _text(policy, "Name")
        linked = any(_text(link, "Enabled").lower() == "true" for link in _children(policy, "LinksTo"))
        for side in ("Computer", "User"):
            for part in _children(_child(policy, side), "ExtensionData"):
                area = _text(part, "Name") or "Settings"
                for label, value in _values(_child(part, "Extension"), ""):
                    out.append(Setting(name, area, label, value, side == "User", linked))
    return out


def _values(node: ET.Element | None, label: str) -> Iterator[tuple[str, str]]:
    stack = [(node, label)] if node is not None else []
    while stack:
        here, near = stack.pop()
        near = here.get("name") or _text(here, "Name") or near
        for key, value in here.attrib.items():
            yield near or key, value
        if here.text and here.text.strip():
            yield near or _tag(here), here.text.strip()
        stack.extend((c, near) for c in reversed(here))


def _seconds(text: str) -> int | None:
    m = re.fullmatch(r"(\d+)([smhdw]?)", text.lower())
    if not m:
        return None
    # The DNS standard ends a TTL at 2^31 - 1 seconds.
    number = int(m[1]) if len(m[1]) <= 10 else 2**31
    return min(number * {"": 1, "s": 1, "m": 60, "h": 3600, "d": DAY, "w": 7 * DAY}[m[2]], 2**31 - 1)


TYPES = {"A", "AAAA", "CNAME", "NS", "SRV", "SOA", "MX", "TXT", "PTR", "CAA", "DNSKEY", "RRSIG", "DS", "NSEC",
         "NSEC3", "NSEC3PARAM", "WINS", "HINFO", "NAPTR", "TLSA", "AFSDB", "RP", "DNAME", "SSHFP"}


def zone(text: str, domain: str) -> list[Record]:
    """A zone file as dnscmd /ZoneExport or any other DNS server writes it."""
    origin, default, last = domain.lower().rstrip("."), None, "@"
    rows: list[tuple[str, str, list[str], int | None, str]] = []

    def full(name: str) -> str:
        name = name.lower()
        if name == "@":
            return origin
        return name[:-1] if name.endswith(".") else f"{name}.{origin}"

    for indented, words in _zone_lines(text):
        if words[0].upper() == "$ORIGIN" and len(words) > 1:
            origin = full(words[1])
            continue
        if words[0].upper() == "$TTL" and len(words) > 1:
            default = _seconds(words[1])
            continue
        if words[0].startswith("$"):
            continue
        if not indented:
            last, words = full(words[0]), words[1:]
        elif last == "@":
            last = origin
        ttl = None
        while words and words[0].upper() not in TYPES:
            if re.fullmatch(r"\[AGE:\d+\]|IN", words[0], re.IGNORECASE):
                pass
            elif _seconds(words[0]) is not None:
                ttl = _seconds(words[0])
            else:
                raise Unreadable(f'The zone file has a line for "{last[:60]}" with "{words[0][:40]}" as its type.')
            words = words[1:]
        if len(words) < 2:
            continue
        kind, data = words[0].upper(), words[1:]
        if kind == "SOA" and default is None and len(data) >= 7:
            default = _seconds(data[6])
        value = {"SRV": 3, "MX": 1}.get(kind, 0)
        if kind in ("CNAME", "NS", "SRV", "MX", "SOA") and len(data) > value:
            rows.append((last, kind, data, ttl, full(data[value])))
        elif kind == "A":
            rows.append((last, kind, data, ttl, data[0]))
    if not rows:
        raise Unreadable("No DNS record was found in this file.")
    return [
        Record(owner, kind, value, ttl if ttl is not None else default if default is not None else 3600, " ".join(data))
        for owner, kind, data, ttl, value in rows
    ]


def _zone_lines(text: str) -> Iterator[tuple[bool, list[str]]]:
    words: list[str] = []
    depth, indented = 0, False
    for line in text.lstrip("\ufeff").splitlines():
        if not depth:
            words, indented = [], line[:1] in (" ", "\t")
        for part in re.findall(r'"[^"]*"|;.*|[()]|[^\s();"]+', line):
            if part.startswith(";"):
                break
            if part in "()":
                depth = max(0, depth + (1 if part == "(" else -1))
            else:
                words.append(part)
        if not depth and words:
            yield indented, words


@dataclass(frozen=True)
class Client:
    name: str
    address: str


def nps(text: str) -> list[Client]:
    root = _xml(text)
    lists = [n for n in root.iter() if _tag(n) == "Clients"]
    if not lists:
        raise Unreadable("This is not a Network Policy Server export: it has no client list.")
    out = []
    for node in lists:
        for c in _child(node, "Children") if _child(node, "Children") is not None else []:
            address = _text(c, "Properties", "IP_Address")
            if address:
                out.append(Client(c.get("name") or _tag(c), address))
    return out


@dataclass(frozen=True)
class Line:
    path: str
    key: str
    value: str
    parts: tuple[str, ...]
    edits: tuple[bool, ...] = ()  # which parts were opened with "edit" and not with "config"


@dataclass(frozen=True)
class Firewall:
    lines: list[Line]
    own: frozenset[str]


SECRET = re.compile(r"secret|passw|psk|private-key|\bkey\b|token|community", re.IGNORECASE)


def firewall(text: str) -> Firewall:
    """A configuration of nested config, edit and set lines."""
    stack: list[str] = []
    lines: list[Line] = []
    own: set[str] = set()
    for raw in text.lstrip("\ufeff").splitlines():
        words = [w.strip('"') for w in re.findall(r'"[^"]*"|\S+', raw.strip())]
        if not words or words[0].startswith("#"):
            continue
        verb, rest = words[0], words[1:]
        if verb in ("config", "edit"):
            stack.append(("" if verb == "config" else "\0") + " ".join(rest))
        elif verb == "next" and stack and stack[-1].startswith("\0"):
            stack.pop()
        elif verb == "end":
            while stack and stack[-1].startswith("\0"):
                stack.pop()
            if stack:
                stack.pop()
        elif verb == "set" and len(rest) > 1 and not SECRET.search(rest[0]):
            path = " / ".join(s.strip("\0") for s in stack)
            lines.append(Line(path, rest[0], " ".join(rest[1:]), tuple(s.strip("\0") for s in stack),
                              tuple(s.startswith("\0") for s in stack)))
            if stack and stack[0] == "system interface" and rest[0] == "ip":
                own.add(rest[1].split("/")[0])
    if not lines:
        raise Unreadable('This is not a firewall configuration with "config", "edit" and "set" lines.')
    return Firewall(lines, frozenset(own))


@dataclass(frozen=True)
class Device:
    name: str
    ip: str
    cells: dict[str, str] = field(hash=False)


def devices(text: str) -> list[Device]:
    try:
        rows = [r for r in csv.reader(io.StringIO(text.lstrip("\ufeff"), newline="")) if any(c.strip() for c in r)]
    except csv.Error as error:
        raise Unreadable(f"This is not a readable CSV file: {error}.") from None
    head = [h.strip().lower() for h in rows[0]] if rows else []
    if "name" not in head or "ip" not in head:
        raise Unreadable('The device list needs a first line with at least the columns "name" and "ip".')
    out = []
    for number, row in enumerate(rows[1:], 2):
        cells = {h: v.strip() for h, v in zip(head, row, strict=False)}
        try:
            ipaddress.ip_address(cells.get("ip", ""))
        except ValueError:
            wrong = cells.get("ip", "")[:40]
            raise Unreadable(f'Line {number} of the device list has "{wrong}" as its address.') from None
        out.append(Device(cells["name"], cells["ip"], {k: v for k, v in cells.items() if k and not SECRET.search(k)}))
    return out


def roles(text: str) -> dict[str, tuple[str, int]]:
    """Installed roles by internal name, with the shown name and the depth in the tree."""
    out = {}
    for line in text.splitlines():
        m = re.match(r"^(\s*)\[X\]\s+(.+?)\s{2,}([\w.-]+)\s+Installed\s*$", line)
        if m:
            out[m[3]] = (m[2], len(m[1]) // 4)
    if not out:
        raise Unreadable("No installed role was found. Use the plain output of Get-WindowsFeature.")
    return out


FSMO = {
    "schema master": ("Schema master", "SchemaMaster"),
    "domain naming master": ("Domain naming master", "DomainNamingMaster"),
    "pdc": ("PDC emulator", "PDCEmulator"),
    "rid pool manager": ("RID master", "RIDMaster"),
    "infrastructure master": ("Infrastructure master", "InfrastructureMaster"),
}


def fsmo(text: str) -> dict[str, str]:
    out = {}
    for line in text.splitlines():
        m = re.match(r"^\s*(.+?)\s{2,}(\S+)\s*$", line)
        if m and m[1].lower() in FSMO:
            out[m[1].lower()] = m[2].lower().rstrip(".")
    if len(out) < 5:
        missing = [v[0] for k, v in FSMO.items() if k not in out]
        raise Unreadable(f"The operation masters are not all listed. Missing: {', '.join(missing)}.")
    return out


READERS = {"dhcp": dhcp, "gpo": gpo, "zone": zone, "nps": nps, "firewall": firewall,
           "devices": devices, "roles": roles, "fsmo": fsmo}
