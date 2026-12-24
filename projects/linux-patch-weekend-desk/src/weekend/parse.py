"""Readers for the command output and exports this desk works on. Each names the line it cannot read."""
import csv
import io
import re
from dataclasses import dataclass, field
from datetime import datetime

from .evr import evr_key

NEVRA = re.compile(r"^(?P<name>.+?)-(?P<evr>(?:\d+:)?[^-\s]+-[^-\s]+)\.(?P<arch>x86_64|aarch64|noarch|i686|ppc64le|s390x)$")
KVER = re.compile(r"^(\d[^-\s]*-[^\s]+?)\.(x86_64|aarch64|ppc64le|s390x)$")
NAME = re.compile(r"[A-Za-z0-9][\w.-]*")
KMOD = re.compile(r"^kmod-nvidia-(?P<driver>\d+(?:\.\d+)+)-(?P<kernel>\d+\.\d+\.\d+-[\w.]+)$")


# dnf lists one row per kernel subpackage; they are all built and booted together.
KERNEL_PARTS = {"kernel", "kernel-core", "kernel-modules", "kernel-modules-core", "kernel-modules-extra",
                "kernel-devel", "kernel-devel-matched"}


class InputError(ValueError):
    pass


@dataclass
class Host:
    name: str
    group: str = "ungrouped"
    vars: dict = field(default_factory=dict)
    collected: datetime | None = None
    running: str | None = None
    arch: str = "x86_64"
    listed: bool = False  # it printed at least one package
    packages: dict[str, list[str]] = field(default_factory=dict)
    boot_free: int | None = None
    stale: list[tuple[str, str]] = field(default_factory=list)
    secure_boot: bool | None = None
    has_gpu: bool = False
    driver: str | None = None
    gpu_error: str | None = None
    dkms: bool = False
    module_errors: list[str] = field(default_factory=list)

    @property
    def image(self) -> bool:
        return self.group == "golden_images"

    @property
    def kernels(self) -> list[str]:
        return sorted(self.packages.get("kernel-core", []), key=evr_key)

    @property
    def pair(self) -> str | None:
        return self.vars.get("ha_pair")

    @property
    def gpus(self) -> int:
        n = self.vars.get("gpus", "0")
        return int(n) if n.isdigit() else 0

    @property
    def kmods(self) -> set[tuple[str, str]]:
        """(driver, kernel version-release without dist) of each precompiled module package installed."""
        return {(m["driver"], m["kernel"]) for n in self.packages if (m := KMOD.match(n))}

    @property
    def module_driver(self) -> str | None:
        """The driver version, also when nvidia-smi is silent but its module package is there."""
        return self.driver or (max(self.kmods)[0] if self.kmods else None)


def kshort(evr: str) -> str:
    """5.14.0-427.35.1.el9_4 -> 5.14.0-427.35.1, the form used in kmod-nvidia package names."""
    return re.sub(r"\.el\d+.*$", "", evr.removeprefix("0:"))


def inventory(text: str) -> dict[str, Host]:
    """An Ansible INI inventory: [group] lines, then host lines with key=value pairs."""
    hosts: dict[str, Host] = {}
    group = "ungrouped"
    for n, raw in enumerate(text.splitlines(), 1):
        line = re.sub(r"(^|\s)[#;].*$", "", raw).strip()
        if not line:
            continue
        m = re.fullmatch(r"\[([\w.:-]+)\]", line)
        if m:
            group = m[1]
            continue
        if group.endswith((":vars", ":children")):
            continue
        name, *pairs = line.split()
        if not NAME.fullmatch(name) or any("=" not in p for p in pairs):
            raise InputError(f"Inventory line {n} is not a host with key=value pairs: {raw.strip()[:80]}")
        hosts[name] = Host(name, group, dict(p.split("=", 1) for p in pairs))
    return hosts


def bundles(text: str, keep: set[str] | None = None) -> list[Host]:
    """Output of collect.sh, for any number of hosts one after the other. Packages outside `keep` are read, not stored."""
    out: list[Host] = []
    h: Host | None = None
    section = ""
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line.startswith("### "):
            section = line[4:].strip()
            if section == "host" or section.startswith("host "):
                name = section[4:].strip()
                if not NAME.fullmatch(name):
                    raise InputError(f"Host evidence line {n} has no usable host name: {line[:80]}")
                h = Host(name)
                out.append(h)
            elif h is None:
                raise InputError(f"Host evidence line {n} comes before any '### host' line. Paste the output of collect.sh.")
            elif section == "nvidia-smi":
                h.has_gpu = True
            continue
        if not line or line.startswith("#"):
            continue
        if h is None:
            raise InputError(f"Host evidence line {n} comes before any '### host' line. Paste the output of collect.sh.")
        if section == "collected":
            h.collected = when(line, f"Host evidence line {n}")
        elif section == "uname -r":
            m = KVER.match(line)
            h.running, h.arch = (m[1], m[2]) if m else (line, h.arch)
        elif section == "rpm -qa":
            m = re.fullmatch(r"(\S+) (\d+:[^-\s]+-[^-\s]+)\.([a-z0-9_]+|\(none\))", line)
            if not m:
                raise InputError(f"Host evidence line {n} is not a 'name epoch:version-release.arch' line: {line[:80]}")
            h.listed = True
            if keep is None or m[1] in keep or m[1].startswith("kmod-nvidia-"):
                h.packages.setdefault(m[1], []).append(m[2])
        elif section == "boot free MB" and line.isdigit():
            h.boot_free = int(line)
        elif section == "stale libraries" and "|" in line:
            unit, pkg = line.split("|", 1)
            h.stale.append((unit, pkg))
        elif section == "secure boot":
            h.secure_boot = "enabled" in line.lower()
        elif section == "dkms status":
            h.dkms = h.dkms or line.startswith("nvidia")
        elif section == "nvidia-smi":
            if re.fullmatch(r"\d+(\.\d+)+", line):
                h.driver = line
            else:
                h.gpu_error = line
        elif section == "module errors":
            h.module_errors.append(line)
    return out


def when(text: str, where: str) -> datetime:
    try:
        d = datetime.fromisoformat(text.strip()).replace(tzinfo=None)
        if not 2000 <= d.year < 2100:
            raise ValueError
        return d
    except ValueError:
        raise InputError(f"{where}: '{text[:40]}' is not a date like 2026-11-14T20:00") from None


@dataclass(frozen=True)
class Fix:
    cve: str
    severity: str
    package: str
    evr: str


def updateinfo(text: str) -> list[Fix]:
    """`dnf updateinfo list --with-cve --all`: id, severity, name-evr.arch. Advisory rows without a CVE are skipped."""
    out = []
    for n, raw in enumerate(text.splitlines(), 1):
        parts = raw.split()
        if parts and parts[0] == "i":
            parts = parts[1:]
        if len(parts) < 3 or not parts[0].startswith("CVE-"):
            continue
        m = NEVRA.match(parts[-1])
        if not m:
            raise InputError(f"Advisory line {n} has no package like name-version-release.arch: {raw.strip()[:80]}")
        evr = m["evr"] if ":" in m["evr"] else "0:" + m["evr"]
        name = "kernel-core" if m["name"] in KERNEL_PARTS else m["name"]
        out.append(Fix(parts[0], parts[1].split("/")[0], name, evr))
    if text.strip() and not out:
        raise InputError("The advisory list has no CVE rows. Run: dnf updateinfo list --with-cve --all")
    return list(dict.fromkeys(out))


@dataclass
class Repo:
    kernels: list[str]
    kmods: set[tuple[str, str]]
    devel: set[str]


def repo(text: str) -> Repo:
    """`dnf --showduplicates list --available kernel-core kernel-devel-matched 'kmod-nvidia-*'`"""
    kernels, kmods, devel = set(), set(), set()
    for n, raw in enumerate(text.splitlines(), 1):
        parts = raw.split()
        if len(parts) != 3 or "." not in parts[0]:
            continue
        name = parts[0].rsplit(".", 1)[0]
        evr = parts[1] if ":" in parts[1] else "0:" + parts[1]
        if "-" not in evr:
            raise InputError(f"Repository line {n} has no version-release: {raw.strip()[:80]}")
        if name == "kernel-core":
            kernels.add(evr)
        elif name == "kernel-devel-matched":
            devel.add(evr)
        elif m := KMOD.match(name):
            kmods.add((m["driver"], m["kernel"]))
    if text.strip() and not kernels:
        raise InputError("The repository list names no kernel-core package.")
    return Repo(sorted(kernels, key=evr_key), kmods, devel)


@dataclass
class ScanRow:
    host: str
    cve: str
    package: str
    wants: str
    due: datetime | None


def scan(text: str) -> list[ScanRow]:
    rows = csv.DictReader(io.StringIO(text.strip()))
    need = {"host", "cve", "package", "fixed_version", "due"}
    have = {(f or "").strip().lower() for f in rows.fieldnames or []}
    if text.strip() and not need <= have:
        raise InputError(f"The scan export needs the columns {', '.join(sorted(need))}. Missing: {', '.join(sorted(need - have))}")
    out = []
    for n, r in enumerate(rows, 2):
        r = {(k or "").strip().lower(): (v or "").strip() if isinstance(v, str) or v is None else "" for k, v in r.items()}
        if not r["host"] and not r["cve"]:
            continue
        if not r["host"] or not r["cve"]:
            raise InputError(f"Scan export line {n} has no host or no CVE.")
        due = when(r["due"], f"Scan export line {n}") if r["due"] else None
        out.append(ScanRow(r["host"], r["cve"], r["package"], r["fixed_version"], due))
    return out


@dataclass
class Job:
    id: str
    name: str
    start: datetime | None
    end: datetime | None
    nodes: list[str]


def nodelist(text: str) -> list[str]:
    """Slurm node lists: a,b or gpu-[01-03,07]."""
    out = []
    for part in re.findall(r"[^,\[]+(?:\[[^\]]*\])?[^,\[]*", text):
        m = re.fullmatch(r"(.*?)\[([^\]]*)\](.*)", part)
        if not m:
            out.append(part)
            continue
        for r in m[2].split(","):
            a, _, b = r.partition("-")
            if not a.isdigit() or (b and not b.isdigit()) or int(b or a) - int(a) > 5000:
                raise InputError(f"Cannot read the node list {text[:60]}")
            out += [f"{m[1]}{i:0{len(a)}d}{m[3]}" for i in range(int(a), int(b or a) + 1)]
    return out


def squeue(text: str) -> list[Job]:
    """`squeue -h -t R -o '%i|%j|%u|%S|%e|%N'`"""
    out = []
    for n, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        p = [x.strip() for x in raw.split("|")]
        if len(p) != 6:
            raise InputError(f"Job line {n} does not have six fields split by '|': {raw.strip()[:80]}")
        start, end = (when(v, f"Job line {n}") if re.match(r"\d{4}-", v) else None for v in (p[3], p[4]))
        out.append(Job(p[0], p[1], start, end, nodelist(p[5])))
    return out
