"""Reads the files a Slurm cluster already has: the inventory, slurm.conf, Open MPI defaults, other services and running jobs."""
import csv
import io
import re
from dataclasses import dataclass, field
from datetime import datetime
from ipaddress import IPv4Address

from .faults import Bad
from .spans import Spans, address, port, spans

ROLES = ("controller", "login", "compute")
EPHEMERAL: Spans = ((32768, 60999),)
MAX_HOSTS, MAX_JOBS, MAX_SERVICES = 400, 400, 60
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,62}")


@dataclass
class Inventory:
    hosts: dict[str, int]
    groups: dict[str, list[str]]
    interface: str | None = None

    def role(self, host: str) -> str | None:
        return next((r for r in ROLES if host in self.groups.get(r, [])), None)

    def addresses(self, names) -> Spans:
        return spans((self.hosts[n], self.hosts[n]) for n in names)


@dataclass
class Slurm:
    controller_ports: Spans = ((6817, 6817),)
    node_port: Spans = ((6818, 6818),)
    srun: Spans | None = None
    srun_line: int = 0
    pmix_line: int = 0
    """Where MpiDefault makes PMIx the way ranks find each other, or 0."""
    accounting: str | None = None
    accounting_port: Spans = ((6819, 6819),)
    nodes: list[str] = field(default_factory=list)


@dataclass
class OpenMpi:
    data: Spans = ((1024, 65535),)
    data_set: bool = False
    control: Spans = EPHEMERAL
    control_set: bool = False


@dataclass(frozen=True)
class Service:
    line: int
    source: str
    to: str
    proto: str
    ports: Spans
    why: str


@dataclass(frozen=True)
class Job:
    id: str
    name: str
    srun_host: str
    nodes: tuple[str, ...]
    ends: str | None


def _lines(text: str, comment: str = "#"):
    for n, raw in enumerate(text.split("\n"), 1):
        line = raw.split(comment, 1)[0].strip()
        if line:
            yield n, line


def expand(text: str, line: int, room: int = MAX_HOSTS) -> list[str]:
    """cn[001-003,007],login1 as single names."""
    out: list[str] = []
    for part in re.findall(r"[^,\[\]]+(?:\[[^\[\]]*\][^,\[\]]*)?", text):
        m = re.fullmatch(r"([^\[\]]*)\[([\d,-]+)\]([^\[\]]*)", part)
        if not m:
            if "[" in part:
                raise Bad(line, f'"{part[:60]}" is not a node list this tool reads.')
            out.append(part.strip())
            continue
        for piece in m[2].split(","):
            lo, _, hi = piece.partition("-")
            hi = hi or lo
            if not lo.isdigit() or not hi.isdigit() or len(hi) > 6 or int(hi) - int(lo) >= room or int(hi) < int(lo):
                raise Bad(line, f'"{piece[:30]}" is not a range of nodes this tool reads.')
            out += [f"{m[1]}{i:0{len(lo)}d}{m[3]}" for i in range(int(lo), int(hi) + 1)]
        if len(out) > room:
            raise Bad(line, f"More than {room} nodes are named here.")
    return out


def read_inventory(text: str) -> Inventory:
    hosts: dict[str, int] = {}
    groups: dict[str, list[str]] = {}
    group, interface = None, None
    for n, line in _lines(text):
        m = re.fullmatch(r"\[([\w-]+)(?::(\w+))?\]", line)
        if m:
            group = (m[1], m[2])
            if m[2] not in (None, "vars", "children"):
                raise Bad(n, f'"{line[:40]}" is not a group this tool reads.')
            continue
        if group and group[1] == "vars":
            key, _, value = line.partition("=")
            if key.strip() == "cluster_interface":
                interface = value.strip().strip("\"'")
            continue
        if group and group[1] == "children":
            raise Bad(n, "Groups of groups are not read here. List the hosts under each group.")
        name, *rest = line.split()
        if not NAME.fullmatch(name):
            raise Bad(n, f'"{name[:40]}" is not a host name this tool reads. Write one host on each line.')
        given = dict(x.partition("=")[::2] for x in rest)
        if "ansible_host" in given:
            try:
                ip = int(IPv4Address(given["ansible_host"]))
            except ValueError:
                raise Bad(n, f'"{given["ansible_host"][:40]}" is not an IPv4 address.') from None
            if name in hosts and hosts[name] != ip:
                raise Bad(n, f"{name} has two different addresses.")
            if ip in hosts.values() and name not in hosts:
                raise Bad(n, f"The address of {name} is already used by another host.")
            hosts[name] = ip
        elif name not in hosts:
            raise Bad(n, f"{name} has no address. Add ansible_host=<IPv4 address>.")
        if len(hosts) > MAX_HOSTS:
            raise Bad(n, f"This tool reads up to {MAX_HOSTS} hosts.")
        members = groups.setdefault(group[0] if group else "ungrouped", [])
        if name not in members:
            members.append(name)
    for r in ROLES:
        if not groups.get(r):
            raise Bad(1, f"The inventory needs a group [{r}] with at least one host.")
    found = Inventory(hosts, groups, interface)
    for name in hosts:
        if sum(name in groups[r] for r in ROLES) > 1:
            raise Bad(1, f"{name} is in more than one of the groups controller, login and compute.")
    return found


def _range(value: str, line: int, key: str) -> Spans:
    try:
        return spans([port(value)])
    except ValueError:
        raise Bad(line, f'{key}: "{value[:40]}" is not a port or a range such as 60001-60400.') from None


def read_slurm(text: str) -> Slurm:
    s = Slurm()
    if not text.strip():
        raise Bad(1, "This file is empty. Paste the slurm.conf of the cluster.")
    kept, start = "", 0
    storage = ""
    for n, raw in enumerate(text.split("\n"), 1):
        line = raw.split("#", 1)[0].rstrip()
        start = start if kept else n
        if line.endswith("\\"):
            kept += line[:-1] + " "
            continue
        line, kept = (kept + line).strip(), ""
        if not line:
            continue
        if line.lower().startswith("include"):
            raise Bad(start, "This file includes another one. Paste both together.")
        pairs = re.findall(r"([A-Za-z]\w*)=(\"[^\"]*\"|\S+)", line)
        if not pairs:
            raise Bad(start, f'"{line[:50]}" is not written as Key=Value.')
        keys = {k.lower(): v.strip('"') for k, v in pairs}
        if "nodename" in keys:
            if keys["nodename"].lower() == "default":
                continue
            if "port" in keys:
                raise Bad(start, "Nodes with a port of their own are not read here.")
            s.nodes += expand(keys["nodename"], start)
            if len(s.nodes) > MAX_HOSTS:
                raise Bad(start, f"This tool reads up to {MAX_HOSTS} nodes.")
        for key, v in keys.items():
            if key == "slurmctldport":
                s.controller_ports = _range(v, start, "SlurmctldPort")
            elif key == "slurmdport":
                s.node_port = _range(v, start, "SlurmdPort")
            elif key == "srunportrange":
                s.srun, s.srun_line = _range(v, start, "SrunPortRange"), start
            elif key == "mpidefault":
                s.pmix_line = start if v.lower().startswith("pmix") else 0
            elif key == "accountingstoragetype":
                storage = v
            elif key == "accountingstoragehost":
                s.accounting = v
            elif key == "accountingstorageport":
                s.accounting_port = _range(v, start, "AccountingStoragePort")
    if kept:
        raise Bad(start, "The file ends in the middle of a line that goes on.")
    if not storage.endswith("slurmdbd"):
        s.accounting = None
    return s


def read_openmpi(text: str) -> OpenMpi:
    o = OpenMpi()
    low, count = 1024, None
    where = 1
    for n, line in _lines(text):
        key, eq, value = (x.strip() for x in line.partition("="))
        if not eq:
            raise Bad(n, f'"{line[:50]}" is not written as key = value.')
        if key in ("btl_tcp_port_min_v4", "btl_tcp_port_range_v4"):
            if not (value.isascii() and value.isdigit() and 0 < int(value[:7]) < 65536):
                raise Bad(n, f"{key} needs a whole number from 1 to 65535.")
            where = n
            if key == "btl_tcp_port_min_v4":
                low = int(value)
            else:
                count = int(value)
        elif key == "oob_tcp_dynamic_ipv4_ports":
            try:
                o.control = spans(port(x.strip()) for x in value.split(","))
            except ValueError:
                raise Bad(n, f'{key}: "{value[:40]}" is not a list of ports.') from None
            o.control_set = True
        elif key == "oob_tcp_static_ipv4_ports":
            raise Bad(n, "Static control ports are not read here. Use oob_tcp_dynamic_ipv4_ports.")
    high = 65535 if count is None else low + count - 1
    if high > 65535:
        raise Bad(where, f"The range starts at {low} and has {count} ports, so it ends above 65535.")
    o.data, o.data_set = ((low, high),), count is not None and high < 65535
    return o


def _table(text: str, header: list[str], cut: str, limit: int, what: str):
    rows = csv.reader(io.StringIO(text), delimiter=cut)
    at, seen = 0, False
    while True:
        try:
            row = next(rows)
        except StopIteration:
            break
        except csv.Error:
            raise Bad(rows.line_num or 1, "This line cannot be read.") from None
        at = rows.line_num
        cells = [c.strip() for c in row]
        if not any(cells) or cells[0].startswith("#"):
            continue
        if not seen:
            if [c.lower() for c in cells] != [h.lower() for h in header]:
                raise Bad(at, f"The first line must be: {cut.join(header)}")
            seen = True
            continue
        if len(cells) != len(header):
            raise Bad(at, f"This line has {len(cells)} fields and needs {len(header)}.")
        limit -= 1
        if limit < 0:
            raise Bad(at, f"This tool reads fewer {what}.")
        yield at, cells
    if not seen:
        raise Bad(1, f"The first line must be: {cut.join(header)}")


SERVICE_HEAD = ["from", "to", "protocol", "ports", "why"]
JOB_HEAD = ["JOBID", "NAME", "EXEC_HOST", "NODELIST", "END_TIME"]
SQUEUE = 'squeue -t R -o "%A|%j|%B|%N|%e"'


def source_addresses(inv: Inventory, source: str) -> Spans | None:
    if source == "any":
        return ((0, 2**32 - 1),)
    if source in inv.groups:
        return inv.addresses(inv.groups[source])
    if source in inv.hosts:
        return inv.addresses([source])
    try:
        return (address(source),)
    except ValueError:
        return None


def read_services(text: str, inv: Inventory) -> list[Service]:
    out = []
    for n, (source, to, proto, ports, why) in _table(text, SERVICE_HEAD, ",", MAX_SERVICES, "services"):
        if source_addresses(inv, source) is None:
            raise Bad(n, f'"{source[:40]}" is no group or host of the inventory, no network and not "any".')
        if to not in ROLES:
            raise Bad(n, f'"{to[:40]}" must be controller, login or compute.')
        if proto not in ("tcp", "udp"):
            raise Bad(n, f'"{proto[:20]}" must be tcp or udp.')
        try:
            found = EPHEMERAL if ports == "ephemeral" else spans(port(x) for x in ports.split())
        except ValueError:
            found = ()
        if not found:
            raise Bad(n, f'"{ports[:40]}" is not a port, a range or the word ephemeral.')
        if not re.fullmatch(r"[^\"\\\x00-\x1f]{1,70}", why):
            raise Bad(n, "Say in up to 70 characters, without quotation marks, why this is needed.")
        out.append(Service(n, source, to, proto, found, why))
    return out


def read_jobs(text: str, inv: Inventory) -> list[Job]:
    out: list[Job] = []
    if not text.strip():
        return out
    for n, (number, name, srun_host, nodes, ends) in _table(text, JOB_HEAD, "|", MAX_JOBS, "running jobs"):
        named = expand(nodes, n)
        for h in (srun_host, *named):
            if inv.role(h) is None:
                raise Bad(n, f'"{h[:40]}" is in none of the groups controller, login and compute.')
        if ends.upper() in ("N/A", "NONE", "UNLIMITED"):
            when = None
        else:
            try:
                when = datetime.strptime(ends, "%Y-%m-%dT%H:%M:%S").isoformat()
            except ValueError:
                raise Bad(n, f'"{ends[:40]}" is not a time such as 2026-03-04T18:30:00.') from None
        out.append(Job(number[:30], name[:60], srun_host, tuple(named), when))
    return out
