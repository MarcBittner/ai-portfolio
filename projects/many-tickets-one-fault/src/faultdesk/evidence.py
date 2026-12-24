"""Reads what an engineer can collect in ten minutes: terminal logs, two DHCP exports and three lists."""
import csv
import io
import re
from dataclasses import dataclass, field
from datetime import datetime
from ipaddress import IPv4Address, IPv4Network
from itertools import pairwise

from . import dhcp, ios
from .ios import Ref, Rejected, Switch, port_name

PROMPT = re.compile(r"^([\w.-]+)[#>]\s*(.*)$")
STATES = {"connected", "notconnect", "err-disabled", "disabled", "inactive", "monitoring", "suspended", "sfpAbsent", "xcvrAbsent"}
UNJUDGED = re.compile(r"\b(vrf|standby|vrrp|port-security|dhcp snooping|arp inspection|router|private-vlan|dot1x|"
                      r"authentication|access-session|ip nat|zone-member|policy|verify source|vlan access-map|access-class|"
                      r"secondary|unnumbered|route-map|dynamic|mode dot1q-tunnel)\b|^interface |^ip route ")
VLAN = re.compile(r"[0-9]{1,4}")
NUMBER = re.compile(r"\d+(?:/\d+)*")
TIMES = ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%m/%d/%Y %I:%M:%S %p",
         "%m/%d/%Y %I:%M %p", "%m/%d/%Y %H:%M", "%m/%d/%Y %H:%M:%S")
TABLES = {
    "tickets": {"ticket", "opened", "asset", "text"},
    "inventory": {"asset", "type", "user", "mac", "switch", "port", "static_ip"},
    "checks": {"check", "from", "to", "protocol", "port", "expect"},
    "scopes": {"scopeid", "subnetmask", "state", "startrange", "endrange"},
    "leases": {"ipaddress", "scopeid", "clientid", "addressstate"},
}
MAX_ROWS = 3000
OUTSIDE = "203.0.113.10"


class Unreadable(Exception):
    def __init__(self, problems):
        self.problems = problems
        super().__init__(problems[0]["message"])


@dataclass
class Asset:
    tag: str
    type: str
    user: str
    mac: str
    switch: str
    port: str
    static: str
    ref: Ref


@dataclass
class Check:
    name: str
    source: str
    target: str
    proto: str
    port: int
    allow: bool


@dataclass
class Ticket:
    id: str
    opened: str
    asset: str
    text: str
    ref: Ref


@dataclass
class Network:
    switches: dict[str, Switch] = field(default_factory=dict)
    scopes: list = field(default_factory=list)
    leases: list = field(default_factory=list)
    assets: dict[str, Asset] = field(default_factory=dict)
    checks: list[Check] = field(default_factory=list)
    tickets: list[Ticket] = field(default_factory=list)
    links: list[tuple] = field(default_factory=list)
    router: str = ""
    routed: bool = False
    gaps: list[str] = field(default_factory=list)
    as_of: datetime | None = None


def when(text: str) -> datetime | None:
    text = " ".join(text.split())
    for f in TIMES:
        try:
            return datetime.strptime(text, f)
        except ValueError:
            continue
    return None


def read(files: dict[str, str]) -> Network:
    net, problems, tables = Network(), [], {}

    def bad(file, line, message):
        problems.append({"file": file, "line": line, "message": message})

    for name, text in files.items():
        lines = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n")
        kind = kind_of(lines)
        if kind == "switch":
            read_log(net, name, lines, bad)
        elif kind in tables:
            bad(name, 1, f"There are two files with {kind}. Remove one of them.")
        elif kind:
            tables[kind] = table(name, lines, bad)
        elif text.strip():
            bad(name, 1, "This file is not recognized. Expected a switch log with “show running-config”, or a CSV with "
                         "the column names of the sample.")
    for kind, what in (("tickets", "the ticket list"), ("inventory", "the inventory"), ("checks", "the list of checks")):
        if kind not in tables and not problems:
            bad("", 0, f"One file is missing: {what}.")
    if not net.switches and not problems:
        bad("", 0, "There is no switch log. Add at least the log of the core switch.")
    if problems:
        raise Unreadable(problems)

    times = [t for r, _ in tables["tickets"] if (t := when(r["opened"]))]
    net.as_of = max(times, default=None)
    read_inventory(net, tables["inventory"], bad)
    read_checks(net, tables["checks"], bad)
    net.tickets = [Ticket(r["ticket"], r["opened"], r["asset"].upper(), r["text"], ref) for r, ref in tables["tickets"]]
    read_dhcp(net, tables, bad)
    join(net)
    if not any(p.ip for s in net.switches.values() for p in s.interfaces.values()):
        bad("", 0, "No switch log has an interface with an IP address. Add the log of the switch or router that "
                   "routes between the VLANs.")
    if len(net.switches) > 1 and not net.links:
        bad("", 0, "The logs do not show how the switches are connected. Add “show cdp neighbors” to them.")
    for sw in net.switches.values():
        used = {n for p in sw.interfaces.values() for n in (p.acl_in, p.acl_out)}
        for acl in sw.acls.values():
            for ref in acl.unread if acl.name in used else []:
                bad(ref.file, ref.line, f"Entry of access list {acl.name} cannot be read: {ref.text} "
                                        "Skipping it would make every answer behind it a guess.")
    if problems:
        raise Unreadable(problems)
    return net


def kind_of(lines) -> str | None:
    head = next((x for x in lines if x.strip() and not x.startswith("#TYPE")), "")
    columns = {c.strip().strip('"').lower() for c in head.split(",")}
    for kind, needed in TABLES.items():
        if needed <= columns:
            return kind
    if any(re.match(r"hostname \S+", x) for x in lines):
        return "switch"
    return None


def table(name, lines, bad) -> list[tuple[dict, Ref]]:
    rows, head = [], None
    try:
        reader = csv.reader(io.StringIO("\n".join(lines)))
        for row in reader:
            if not any(c.strip() for c in row) or (head is None and row[0].startswith("#TYPE")):
                continue
            n = reader.line_num
            if head is None:
                head = [c.strip().lower() for c in row]
            elif len(row) != len(head):
                bad(name, n, f"The first line has {len(head)} fields, this row has {len(row)}.")
            else:
                rows.append((dict(zip(head, (c.strip() for c in row))), Ref(name, n, lines[n - 1])))
            if len(rows) > MAX_ROWS:
                bad(name, n, f"A list can hold {MAX_ROWS} rows at most.")
                break
    except csv.Error as e:
        bad(name, 1, f"This CSV cannot be read: {e}.")
    return rows


def status_of(line) -> tuple[str, str, str] | None:
    """Port, state and VLAN. The name in between is free text, so the state is the word before a VLAN."""
    words = line.split()
    for state, vlan in pairwise(words[1:]):
        if state in STATES and (vlan in ("trunk", "routed", "unassigned") or VLAN.fullmatch(vlan)):
            return words[0], state, vlan
    return None


def neighbour_of(line) -> tuple[str, str, str] | None:
    """Device, local port and far port. A long device name stands on the line above, then the first is empty."""
    words = line.split()
    device = words.pop(0) if words and not line[0].isspace() else ""
    if len(words) < 4 or not (words[0].isalpha() and NUMBER.fullmatch(words[1]) and words[2].isdecimal()):
        return None
    far = words[-1] if words[-1][0].isalpha() else words[-2] + words[-1]
    return device, words[0] + words[1], far


def read_log(net, file, lines, bad):
    if long := [n for n, line in enumerate(lines, 1) if len(line) > ios.MAX_LINE]:
        return bad(file, long[0], f"This line has more than {ios.MAX_LINE} characters. A switch does not print such a line.")
    sections, section, host = {}, None, None
    for n, line in enumerate(lines, 1):
        m = PROMPT.match(line)
        if m:
            command = m[2].lower()
            section = None
            if re.match(r"sh\w*\s", command):
                section = next((s for s, p in (("run", r"\srun"), ("err", r"int\S*\s+stat\S*\s+err"),
                                               ("status", r"int\S*\s+stat"), ("cdp", r"cdp\s+nei\S*\s*$"),
                                               ("mac", r"mac[\s-]add")) if re.search(p, command)), None)
            continue
        if section is None and not sections and re.match(r"(version|hostname) ", line):
            section = "run"
        if section:
            sections.setdefault(section, []).append((n, line))
        if m := re.match(r"hostname (\S+)", line):
            host = m[1].upper()
    if not sections.get("run"):
        return bad(file, 1, "This log has no “show running-config”.")
    if host in net.switches:
        return bad(file, 1, f"There are two logs of {host}. Remove the older one.")
    sw = net.switches[host] = ios.read_config(host, sections["run"], file)
    for n, line in sections.get("status", []):
        found = status_of(line)
        try:
            port = sw.interfaces.get(port_name(found[0])) if found else None
        except Rejected:
            continue
        if port:
            port.status = found[1]
            port.refs["status"] = Ref(file, n, line.strip())
            if found[2] == "trunk":
                port.mode = "trunk"
    for n, line in sections.get("err", []):
        words = line.split()
        if "err-disabled" in words[:-1]:
            try:
                port = sw.interfaces.get(port_name(words[0]))
            except Rejected:
                continue
            if port:
                port.refs["reason"] = Ref(file, n, line.strip())
    device = ""
    for n, line in sections.get("cdp", []):
        if near := neighbour_of(line):
            try:
                far = (near[0] or device).split(".")[0].upper()
                sw.neighbours.append((port_name(near[1]), far, port_name(near[2])))
            except Rejected:
                continue
        elif re.fullmatch(r"\S+\s*", line):
            device = line.strip()
    for n, line in sections.get("mac", []):
        words = line.replace("*", " ").split()
        if len(words) > 2 and VLAN.fullmatch(words[0]) and (mac := dhcp.mac_of(words[1])):
            try:
                sw.macs.append((int(words[0]), mac, port_name(words[-1])))
            except Rejected:
                continue
    odd = [r for r in sw.unread if UNJUDGED.search(r.text)]
    net.gaps += [f"{r.file} line {r.line} is not part of the answer: {r.text}" for r in odd[:8]]
    if len(odd) > 8:
        net.gaps.append(f"{file} has {len(odd) - 8} more lines of that sort.")
    for key, command, so in (("status", "show interfaces status", "every port counts as connected"),
                             ("mac", "show mac address-table", "devices are placed where the inventory says")):
        if not sections.get(key):
            net.gaps.append(f"{file} has no “{command}”, so {so}.")


def read_inventory(net, rows, bad):
    for r, ref in rows:
        tag, mac = r["asset"].upper(), dhcp.mac_of(r["mac"])
        try:
            port = port_name(r["port"]) if r["port"] else ""
            static = ios.address(r["static_ip"]) if r["static_ip"] else ""
        except Rejected as e:
            bad(ref.file, ref.line, str(e))
            continue
        if not tag or tag in net.assets:
            bad(ref.file, ref.line, f"The asset tag “{r['asset']}” is empty or used twice.")
        elif not mac:
            bad(ref.file, ref.line, f"“{r['mac']}” is not a MAC address.")
        else:
            net.assets[tag] = Asset(tag, r["type"].lower(), r["user"], mac, r["switch"].upper(), port, static, ref)


def read_checks(net, rows, bad):
    types = {a.type for a in net.assets.values()}
    for r, ref in rows:
        ends = []
        for side in (r["from"], r["to"]):
            if side.upper() in net.assets:
                ends.append(side.upper())
            elif side.lower() in types or side.lower() == "internet":
                ends.append(side.lower())
            else:
                bad(ref.file, ref.line, f"“{side}” is neither an asset, a type in the inventory, nor internet.")
        proto, expect = r["protocol"].lower(), r["expect"].lower()
        if proto not in ("tcp", "udp") or not re.fullmatch(r"[0-9]{1,5}", r["port"]) or int(r["port"]) > 65535:
            bad(ref.file, ref.line, "A check needs tcp or udp and a port number.")
        elif expect not in ("allow", "deny"):
            bad(ref.file, ref.line, "The column expect holds allow or deny.")
        elif len(ends) == 2 and ends[0] == "internet":
            bad(ref.file, ref.line, "A check cannot start on the internet.")
        elif len(ends) == 2 and ends[0] in types and ends[1] in types:
            bad(ref.file, ref.line, "One side of a check has to be a single asset or internet.")
        elif len(ends) == 2:
            net.checks.append(Check(r["check"], *ends, proto, int(r["port"]), expect == "allow"))
    if len(net.checks) * len(net.assets) > 60_000:
        bad(rows[0][1].file, 1, "Too many checks for this many assets. Split the list.")


def read_dhcp(net, tables, bad):
    for r, ref in tables.get("scopes", []):
        try:
            a, b = (int(IPv4Address(ios.address(r[k]))) for k in ("startrange", "endrange"))
            network = IPv4Network(f"{ios.address(r['scopeid'])}/{r['subnetmask']}", strict=False)
        except (Rejected, ValueError) as e:
            bad(ref.file, ref.line, str(e) if isinstance(e, Rejected) else "The subnet mask cannot be read.")
            continue
        if a > b:
            bad(ref.file, ref.line, "The range ends before it starts.")
            continue
        net.scopes.append(dhcp.Scope(r["scopeid"], network, r.get("name", ""), r["state"].lower() == "active", a, b, ref))
    for r, ref in tables.get("leases", []):
        mac = dhcp.mac_of(r["clientid"])
        try:
            ip = int(IPv4Address(ios.address(r["ipaddress"])))
        except Rejected as e:
            bad(ref.file, ref.line, str(e))
            continue
        ends = when(r.get("leaseexpirytime", ""))
        reserved = "reservation" in r["addressstate"].lower()
        expired = r["addressstate"].lower() == "expired" or bool(ends and net.as_of and ends < net.as_of)
        net.leases.append(dhcp.Lease(ip, r["scopeid"], mac or "", r.get("hostname", ""), reserved or not expired, ref))
    if "scopes" not in tables:
        net.gaps.append("There is no DHCP scope export, so an address is assumed wherever a relay points to a server.")
    elif "leases" not in tables:
        net.gaps.append("There is no DHCP lease export, so every scope counts as empty.")


def join(net):
    def routed(sw):
        return sw.routing, sum(p.ip is not None for p in sw.interfaces.values())
    net.router = max(net.switches.values(), key=routed).name
    net.routed = net.switches[net.router].routing
    seen = set()
    for sw in net.switches.values():
        for port, far, far_port in sw.neighbours:
            other = net.switches.get(far)
            if not other or port not in sw.interfaces or far_port not in other.interfaces:
                continue
            link = tuple(sorted(((sw.name, port), (far, far_port))))
            if link not in seen:
                seen.add(link)
                net.links.append(link)
