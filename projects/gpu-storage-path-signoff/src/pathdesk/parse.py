"""Reads one capture: the plain output of the usual Linux, RDMA, GPU, Kubernetes and switch commands.

Every value keeps the line it came from. Names are taken only when they match a strict pattern, because they
end up in the files we generate.
"""
import json
import re
from dataclasses import dataclass, field
from datetime import datetime

GIB = 1024**3 / 1e9
MAX_GPUS = 16
NIC = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,31}")
NETDEV = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,14}")
BDF = re.compile(r"(?:([0-9A-Fa-f]{4,8}):)?([0-9A-Fa-f]{2}):([0-9A-Fa-f]{2})\.([0-7])")
CHANGE_ID = re.compile(r"(gds|acs|iommu|topology-policy|(?:link|rate|mtu|pfc-host|pfc-switch|loss|far|version):[\w.-]{1,32})")

HEADS = {  # section key -> how its command line starts
    "date": "date", "boot": "uptime", "kernel": "uname", "ofed": "ofed_info", "gpus": "nvidia-smi",
    "netdevs": "rdma link", "sysfs": "rdma sysfs", "verbs": "ibv_devinfo", "pci": "lspci", "qos": "mlnx_qos",
    "modules": "lsmod", "gds": "gdscheck", "bench": "gdsio", "kubelet": "kubelet", "switch": "switch",
    "changes": "change log"}


@dataclass(frozen=True)
class Ref:
    line: int
    text: str


@dataclass
class Pci:
    bdf: str
    socket: int = 0
    speed: float | None = None
    width: int | None = None
    cap_speed: float | None = None
    cap_width: int | None = None
    payload: int = 256
    buses: tuple[int, int] | None = None  # secondary, subordinate: the buses behind a bridge
    redirect: bool | None = None
    denied: bool = False
    has_acs: bool = False
    refs: dict = field(default_factory=dict)


@dataclass
class Qos:
    trust: str | None = None
    dscp_prio: dict = field(default_factory=dict)
    pfc: list | None = None
    refs: dict = field(default_factory=dict)


@dataclass
class Nic:
    name: str
    bdf: str | None = None
    netdev: str | None = None
    gbps: float | None = None
    active: bool | None = None
    mtu: int | None = None
    ethernet: bool = True
    tclass: int | None = None
    received: int | None = None
    lost: int | None = None
    qos: Qos | None = None
    refs: dict = field(default_factory=dict)


@dataclass
class Gpu:
    index: int
    bdf: str
    ref: Ref


@dataclass
class Capture:
    gpus: dict = field(default_factory=dict)
    nics: dict = field(default_factory=dict)
    pci: dict = field(default_factory=dict)
    bench: dict = field(default_factory=dict)  # gpu -> (GB/s or None, Ref, reason it does not count)
    versions: dict = field(default_factory=dict)  # driver, kernel, ofed -> (text, Ref)
    modules: dict | None = None
    gds: dict = field(default_factory=dict)
    policy: tuple | None = None
    switch: dict | None = None
    switch_lines: list = field(default_factory=list)
    captured: datetime | None = None
    boot: tuple | None = None
    changes: list | None = None
    missing: dict = field(default_factory=dict)  # section key -> why


class BadInput(ValueError):
    pass


def bdf_of(text):
    m = BDF.search(text)
    return f"{int(m[1] or '0', 16):04x}:{m[2]}:{m[3]}.{m[4]}".lower() if m else None


def moment(text):
    """Capture tools print local time with or without an offset; one node has one clock, so the offset is dropped."""
    m = re.search(r"(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d)(:\d\d)?", text)
    try:
        return datetime.fromisoformat(f"{m[1]}T{m[2]}{m[3] or ':00'}") if m else None
    except ValueError:
        return None


def split(text):
    sections, current = [], None
    for i, line in enumerate(text.split("\n"), 1):
        if line.startswith("##>"):
            head = line[3:].strip()
            current = (head, [])
            sections.append(current)
        elif current and line.strip():
            whole = current[0].startswith((HEADS["kubelet"], HEADS["switch"]))  # JSON may sit on one line
            current[1].append(Ref(i, line.rstrip() if whole else line.rstrip()[:4000]))
    return sections


def parse(text):
    sections = split(text)
    if not any(h.startswith(p) for h, _ in sections for p in HEADS.values()):
        raise BadInput("No section found in the capture. Each one starts with a line like \"##> lspci -vvv\". "
                       "The collector script writes them for you.")
    cap = Capture()
    seen = set()
    for key, start in HEADS.items():  # in this order, so that NIC names exist before their settings are read
        for head, lines in sections:
            if head.startswith(start):
                READERS[key](cap, head, lines)
                seen.add(key)
    for key in HEADS:
        if key not in seen:
            cap.missing[key] = "not in the capture"
    return cap


def read_date(cap, _, lines):
    cap.captured = next((t for r in lines if (t := moment(r.text))), None)
    if not cap.captured:
        cap.missing["date"] = "no date in it"


def read_boot(cap, _, lines):
    cap.boot = next(((t, r) for r in lines if (t := moment(r.text))), None)
    if not cap.boot:
        cap.missing["boot"] = "no boot time in it"


def version_reader(key, name, pattern):
    def read(cap, _, lines):
        found = next(((m[0], r) for r in lines if (m := re.search(pattern, r.text))), None)
        if found:
            cap.versions[name] = found
        else:
            cap.missing[key] = "no version in it"
    return read


def read_gpus(cap, _, lines):
    for r in lines:
        parts = [p.strip() for p in r.text.split(",")]
        if len(parts) < 2 or not re.fullmatch(r"\d{1,3}", parts[0]) or not bdf_of(parts[1]):
            continue
        cap.gpus[int(parts[0])] = Gpu(int(parts[0]), bdf_of(parts[1]), r)
        if len(parts) > 2 and re.fullmatch(r"\d[\d.]{0,20}", parts[2]):
            cap.versions.setdefault("driver", (parts[2], r))
    if len(cap.gpus) > MAX_GPUS:
        raise BadInput(f"The capture lists {len(cap.gpus)} GPUs. One node with up to {MAX_GPUS} is read at a time.")
    if not cap.gpus or "driver" not in cap.versions:
        cap.missing["gpus"] = "no line with index, bus address and driver version"


def nic(cap, name):
    if len(cap.nics) > 256:
        raise BadInput("The capture lists more than 256 RDMA devices. One node is read at a time.")
    return cap.nics.setdefault(name, Nic(name))


def read_netdevs(cap, _, lines):
    for r in lines:
        m = re.match(r"\s*(?:\d+/\d+: )?(?:link )?(\S+)/1:? state .*netdev (\S+)\s*$", r.text)
        if m and NIC.fullmatch(m[1]) and NETDEV.fullmatch(m[2]):
            nic(cap, m[1]).netdev = m[2]


def read_sysfs(cap, _, lines):
    for r in lines:
        m = re.match(r"/sys/class/infiniband/([^/]{1,40})/(\S*?):(.{0,200})$", r.text)
        if not m or not NIC.fullmatch(m[1]):
            continue
        n, path, value = nic(cap, m[1]), m[2], m[3]
        number = int(d[0]) if (d := re.search(r"\d{1,18}", value)) else None
        if path.endswith("uevent") and value.startswith("PCI_SLOT_NAME="):
            n.bdf = bdf_of(value)
        elif path == "ports/1/rate" and number is not None:
            n.gbps, n.refs["rate"] = float(number), r
        elif path == "ports/1/state":
            n.active, n.refs["state"] = "ACTIVE" in value, r
        elif path == "tc/1/traffic_class" and number is not None:
            n.tclass, n.refs["tclass"] = number, r
        elif path.endswith("/port_rcv_packets"):
            n.received = number
        elif path.endswith("/out_of_sequence"):
            n.lost, n.refs["lost"] = number, r
    if not any(n.bdf and n.gbps is not None for n in cap.nics.values()):
        cap.missing["sysfs"] = "no RDMA device with a bus address and a rate"


def read_verbs(cap, _, lines):
    n = None
    for r in lines:
        t = r.text.strip()
        if m := re.match(r"hca_id:\s*(\S+)", t):
            n = nic(cap, m[1]) if NIC.fullmatch(m[1]) else None
        elif n and (m := re.match(r"active_mtu:\s*(\d{3,5})\b", t)):
            n.mtu, n.refs["mtu"] = max(256, int(m[1])), r
        elif n and t.startswith("link_layer:"):
            n.ethernet = "InfiniBand" not in t


def read_pci(cap, _, lines):
    d = None
    for r in lines:
        t = r.text.strip()
        if not r.text[0].isspace():
            bdf = bdf_of(r.text[:20])
            d = cap.pci.setdefault(bdf, Pci(bdf)) if bdf else None
        elif d is None:
            continue
        elif m := re.match(r"NUMA node: (\d{1,2})$", t):
            d.socket = int(m[1])
        elif m := re.match(r"Bus: primary=[0-9a-f]{2}, secondary=([0-9a-f]{2}), subordinate=([0-9a-f]{2})", t):
            d.buses = (int(m[1], 16), int(m[2], 16))
        elif m := re.match(r"LnkCap:.*?Speed (\d{1,3}(?:\.\d)?)GT/s.*?Width x(\d{1,2})\b", t):
            d.cap_speed, d.cap_width = float(m[1]), int(m[2])
        elif m := re.match(r"LnkSta:\s*Speed (\d{1,3}(?:\.\d)?)GT/s.*?Width x(\d{1,2})\b", t):
            d.speed, d.width, d.refs["link"] = float(m[1]), int(m[2]), r
        elif m := re.match(r"MaxPayload (\d{3,4}) bytes", t):
            d.payload = int(m[1])
        elif t.startswith("ACSCtl:"):
            d.redirect, d.refs["acs"] = "ReqRedir+" in t or "CmpltRedir+" in t, r
        elif t.startswith("ACSCap:") or "Access Control Services" in t:
            d.has_acs = True
        elif "access denied" in t:
            d.denied = True
    if any(d.denied for d in cap.pci.values()):
        cap.missing["pci"] = "capabilities hidden, run lspci as root"
    elif not cap.pci:
        cap.missing["pci"] = "no PCI device in it"
    elif not any(d.buses for d in cap.pci.values()):
        cap.missing["pci"] = "no bridge in it, so nobody can tell which NIC sits next to which GPU"


def read_qos(cap, head, lines):
    dev = head.split()[-1]
    owner = next((n for n in cap.nics.values() if n.netdev == dev), None)
    if not owner:
        return
    q = Qos()
    for r in lines:
        t = r.text.strip()
        if m := re.match(r"Priority trust state: (\w+)", t):
            q.trust, q.refs["trust"] = m[1].lower(), r
        elif m := re.match(r"prio:([0-7]) dscp:([\d,]+)", t):
            q.dscp_prio.update({int(x): int(m[1]) for x in m[2].split(",") if re.fullmatch(r"\d\d?", x)})
        elif m := re.match(r"enabled((?:\s+[01]){8})$", t):
            q.pfc, q.refs["pfc"] = [int(x) for x in m[1].split()], r
    if q.trust and q.pfc:
        owner.qos = q


def read_modules(cap, _, lines):
    cap.modules = {r.text.split()[0]: r for r in lines}
    if "nvidia" not in cap.modules:
        cap.missing["modules"] = "no nvidia module in it"


def read_gds(cap, _, lines):
    for r in lines:
        t = r.text.strip()
        if m := re.match(r"(NVMeOF|Userspace RDMA)\s*:\s*(Supported|Unsupported)", t):
            cap.gds[m[1]] = (m[2] == "Supported", r)
        elif m := re.match(r"IOMMU\s*:\s*(\w+)", t):
            cap.gds["iommu"] = (m[1].lower() != "disabled", r)
    if len(cap.gds) < 3:
        cap.missing["gds"] = "the support lines or the IOMMU line are not in it"


def read_bench(cap, head, lines):
    m = re.search(r" -d (\d{1,3})\b", head)
    if not m:
        return
    for r in lines:
        t = re.search(r"IoType: (\w+) XferType: (\w+) .*Throughput: (\d{1,9}(?:\.\d{1,12})?) GiB/sec", r.text)
        if not t:
            continue
        why = None
        if t[1] != "READ":
            why = f"a {t[1].lower()} test, a read test is needed (-I 0)"
        elif t[2] != "GPUD":
            why = f"copied through the CPU ({t[2]}), run it with -x 0"
        cap.bench[int(m[1])] = (None if why else round(float(t[3]) * GIB, 2), r, why)


def read_kubelet(cap, _, lines):
    try:
        config = json.loads("\n".join(r.text for r in lines))
        config = config.get("kubeletconfig", config)
        policy = str(config.get("topologyManagerPolicy", "none"))[:40]
        ref = next((r for r in lines if "topologyManagerPolicy" in r.text), lines[0])
        cap.policy = (policy, ref)
    except (ValueError, AttributeError, RecursionError, IndexError):
        cap.missing["kubelet"] = "not the JSON of the kubelet's configz"


def read_switch(cap, _, lines):
    try:
        config = json.loads("\n".join(r.text for r in lines))
        if not isinstance(config["PORT_QOS_MAP"], dict) or not isinstance(config["DSCP_TO_TC_MAP"], dict):
            raise TypeError
        cap.switch, cap.switch_lines = config, lines
    except (ValueError, KeyError, TypeError, RecursionError):
        cap.missing["switch"] = "not a config_db.json with PORT_QOS_MAP and DSCP_TO_TC_MAP"


def read_changes(cap, _, lines):
    cap.changes = []
    for r in lines[:200]:
        if r.text.startswith("#"):
            continue
        parts = r.text.split(None, 2)
        when = moment(parts[0])
        if when and len(parts) > 1 and CHANGE_ID.fullmatch(parts[1]):
            cap.changes.append((when, parts[1], parts[2][:200] if len(parts) > 2 else "", r))
        else:
            cap.missing["changes"] = f"line {r.line} is not \"time, finding id, note\""


READERS = {
    "date": read_date, "boot": read_boot, "kernel": version_reader("kernel", "kernel", r"\d+\.\d+\.\d+[\w.-]{0,40}"),
    "ofed": version_reader("ofed", "ofed", r"\d\d\.\d\d-[\d.-]{1,20}\d"), "gpus": read_gpus, "netdevs": read_netdevs,
    "sysfs": read_sysfs, "verbs": read_verbs, "pci": read_pci, "qos": read_qos, "modules": read_modules,
    "gds": read_gds, "bench": read_bench, "kubelet": read_kubelet, "switch": read_switch, "changes": read_changes}


def switch_port(cap, port, dscp):
    """The traffic class a DSCP value lands in on this port, the classes it pauses, and the lines that say so."""
    entry = cap.switch["PORT_QOS_MAP"].get(port)
    if not isinstance(entry, dict):
        return None, set(), None
    name = str(entry.get("dscp_to_tc_map", "")).strip("[]").split("|")[-1]  # older releases write [TABLE|NAME]
    table = cap.switch["DSCP_TO_TC_MAP"].get(name)
    tc = table.get(str(dscp)) if isinstance(table, dict) else None
    tc = int(tc) if re.fullmatch(r"[0-7]", str(tc)) else None
    paused = {int(x) for x in re.findall(r"[0-7]", str(entry.get("pfc_enable", "")))}
    return tc, paused, line_of(cap, port)


def lossless_target(cap, port):
    """The DSCP value and class a host should use on this port: one the switch already pauses, else the usual 26 and 3."""
    if cap.switch and port:
        for dscp in [26, *range(64)]:
            tc, paused, _ = switch_port(cap, port, dscp)
            if tc in paused and dscp >> 3 == tc:
                return dscp, tc
    return 26, 3


def line_of(cap, port):
    """The pfc_enable line of one port, or the closest line above it."""
    start = next((i for i, r in enumerate(cap.switch_lines) if '"PORT_QOS_MAP"' in r.text), 0)
    at = next((i for i in range(start, len(cap.switch_lines)) if f'"{port}"' in cap.switch_lines[i].text), start)
    for r in cap.switch_lines[at:at + 12]:
        if "pfc_enable" in r.text:
            return r
    return cap.switch_lines[at]
