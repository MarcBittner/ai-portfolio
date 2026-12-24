"""Where each machine goes, how big it should be, and why. Rules only."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .model import VM

SKUS = [
    ("Standard_B2s", 2, 4, 30), ("Standard_B2ms", 2, 8, 60), ("Standard_D2s_v5", 2, 8, 70),
    ("Standard_E2s_v5", 2, 16, 92), ("Standard_D4s_v5", 4, 16, 140), ("Standard_E4s_v5", 4, 32, 184),
    ("Standard_D8s_v5", 8, 32, 280), ("Standard_E8s_v5", 8, 64, 368), ("Standard_D16s_v5", 16, 64, 560),
    ("Standard_E16s_v5", 16, 128, 736), ("Standard_E32s_v5", 32, 256, 1472), ("Standard_E64s_v5", 64, 512, 2944),
]
TARGETS = {
    "azure-vm": "Move to an Azure VM",
    "azure-files": "Move the shares to Azure Files",
    "rebuild": "Build new in Azure",
    "stay": "Keep on vSphere",
    "retire": "Retire",
}
NOTE_RULES = [
    (("usb", "dongle", "serial port", "gpu passthrough"), "Needs hardware plugged into the host"),
    (("within 5 ms", "within 10 ms", "millisecond", "real-time", "latency"), "Needs a reply faster than a WAN link can promise"),
]
OUT_OF_SUPPORT = ("2008", "2012", "ubuntu 18.04", "ubuntu 16.04", "centos 6", "centos 7")


@dataclass
class Assessment:
    name: str
    target: str
    sku: str
    monthly_usd: int
    reasons: list[str]
    warnings: list[str]
    unread_note: str


def note_hold(note: str) -> str:
    low = note.lower()
    return next((why for words, why in NOTE_RULES if any(w in low for w in words)), "")


def size(vm: VM) -> tuple[str, int]:
    need_cpu = max(1, math.ceil(vm.vcpu * vm.cpu_p95 / 100 / 0.65))
    need_ram = vm.ram_gb * vm.mem_p95 / 100 / 0.75
    burstable = vm.cpu_p95 < 20
    for sku, cpu, ram, usd in SKUS:
        if sku.startswith("Standard_B") and not burstable:
            continue
        if cpu >= need_cpu and ram >= need_ram:
            return sku, usd
    return SKUS[-1][0], SKUS[-1][3]


def assess(vm: VM, holds: set[str]) -> Assessment:
    reasons: list[str] = []
    warnings: list[str] = []
    unread = ""
    sku, usd = "", 0
    old = any(x in vm.os.lower() for x in OUT_OF_SUPPORT)
    hold = note_hold(vm.note)
    if not vm.on:
        target = "retire"
        reasons.append("Powered off in the export. Confirm with its owner, back it up, then delete.")
    elif hold or vm.name in holds:
        target = "stay"
        reasons.append(f"{hold or 'Held on vSphere by you after reading'}: \u201c{vm.note}\u201d")
    elif vm.role == "domain-controller":
        target = "rebuild"
        sku, usd = "Standard_D2s_v5", 70
        reasons.append("Add a new domain controller in Azure and let it replicate. Domain controllers are not copied.")
    elif vm.role == "fileserver":
        target = "azure-files"
        usd = round(vm.disk_gb * 0.06)
        reasons.append(f"A file server with {vm.disk_gb:,.0f} GB. Azure Files takes the shares, so there is no OS to patch.")
    else:
        target = "azure-vm"
        sku, usd = size(vm)
        reasons.append(f"Busy-hour use is {vm.cpu_p95:.0f}% of {vm.vcpu} vCPU and {vm.mem_p95:.0f}% of {vm.ram_gb:g} GB,"
                       f" so it fits {sku}.")
    if vm.note and not hold and vm.name not in holds and vm.on:
        unread = vm.note
    if old and vm.on:
        warnings.append(f"{vm.os} is past end of support. Plan the in-place upgrade or a rebuild.")
    if vm.on and target != "rebuild" and (vm.restore_tested_days is None or vm.restore_tested_days > 90):
        when = "never" if vm.restore_tested_days is None else f"{vm.restore_tested_days} days ago"
        warnings.append(f"Last restore test: {when}. Test a restore before this machine moves.")
    return Assessment(vm.name, target, sku, usd, reasons, warnings, unread)


def cluster_after(vms: list[VM], results: list[Assessment], hosts: int, cores: int, ram_gb: int) -> dict:
    stay = {a.name for a in results if a.target == "stay"}
    vcpu = sum(v.vcpu for v in vms if v.name in stay)
    ram = sum(v.ram_gb for v in vms if v.name in stay)
    working = max(math.ceil(vcpu / (cores * 4)), math.ceil(ram / (ram_gb * 0.85)))
    needed = working + 1 if working else 0
    return {"vms": len(stay), "vcpu": vcpu, "ram_gb": ram, "hosts_now": hosts, "hosts_needed": max(needed, 2) if working else 0,
            "rule": "4 vCPU per core, 85% of memory, one spare host, two hosts at least"}
