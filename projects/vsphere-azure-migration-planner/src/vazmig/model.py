"""Parse and validate the inventory export."""

from __future__ import annotations

import csv
import io
import ipaddress
import re
from dataclasses import dataclass, field

from .data import HEADER

MAX_VMS = 200
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,62}$")


class InventoryError(ValueError):
    pass


@dataclass
class VM:
    name: str
    on: bool
    os: str
    vcpu: int
    ram_gb: float
    disk_gb: float
    cpu_p95: float
    mem_p95: float
    vlan: str
    role: str
    restore_tested_days: int | None
    note: str
    flows: list[tuple[str, int]] = field(default_factory=list)


def _num(row: dict, key: str, line: int, low: float, high: float) -> float:
    try:
        value = float(row[key])
    except (TypeError, ValueError):
        raise InventoryError(f"line {line}: {key} is not a number") from None
    if not low <= value <= high:
        raise InventoryError(f"line {line}: {key} must be between {low:g} and {high:g}")
    return value


def parse(text: str) -> list[VM]:
    reader = csv.DictReader(io.StringIO(text.strip()))
    wanted = HEADER.split(",")
    if reader.fieldnames is None or [f.strip() for f in reader.fieldnames] != wanted:
        raise InventoryError("first line must be: " + HEADER)
    vms: list[VM] = []
    for line, raw in enumerate(reader, start=2):
        if None in raw or None in raw.values():
            raise InventoryError(f"line {line}: expected {len(wanted)} columns")
        row = {k.strip(): v.strip() for k, v in raw.items()}
        if not NAME.match(row["name"]):
            raise InventoryError(f"line {line}: name may hold letters, digits and hyphens only")
        flows = []
        for part in filter(None, (p.strip() for p in row["depends_on"].split(";"))):
            target, _, port = part.partition(":")
            if not port.isdigit() or not 0 < int(port) < 65536:
                raise InventoryError(f"line {line}: depends_on entries are name:port")
            flows.append((target.strip(), int(port)))
        tested = row["restore_tested_days"]
        vms.append(VM(
            name=row["name"],
            on=row["power"].lower() == "on",
            os=row["os"][:60],
            vcpu=int(_num(row, "vcpu", line, 1, 128)),
            ram_gb=_num(row, "ram_gb", line, 1, 1024),
            disk_gb=_num(row, "disk_gb", line, 1, 65536),
            cpu_p95=_num(row, "cpu_p95", line, 0, 100),
            mem_p95=_num(row, "mem_p95", line, 0, 100),
            vlan=row["vlan"].lower()[:30],
            role=row["role"].lower()[:30],
            restore_tested_days=int(_num(row, "restore_tested_days", line, 0, 36500)) if tested else None,
            note=row["note"][:300],
            flows=flows,
        ))
    if not vms:
        raise InventoryError("the inventory has no machines")
    if len(vms) > MAX_VMS:
        raise InventoryError(f"at most {MAX_VMS} machines")
    names = [v.name.lower() for v in vms]
    if len(set(names)) != len(names):
        raise InventoryError("machine names must be unique")
    known = {v.name for v in vms}
    for v in vms:
        for target, _ in v.flows:
            if target not in known:
                raise InventoryError(f"{v.name} depends on {target!r}, which is not in the inventory")
    return vms


def network(cidr: str) -> ipaddress.IPv4Network:
    try:
        net = ipaddress.ip_network(cidr.strip(), strict=True)
    except ValueError:
        raise InventoryError(f"{cidr!r} is not a network address such as 10.60.0.0/20") from None
    if net.version != 4 or not 16 <= net.prefixlen <= 22 or not net.is_private:
        raise InventoryError("the Azure address space must be a private IPv4 range between /16 and /22")
    return net
