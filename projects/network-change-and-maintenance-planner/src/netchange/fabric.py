"""Synthetic 4-spine / 8-leaf Ethernet fabric. Every name, number and tenant is invented."""

from __future__ import annotations

LINK_GBPS = 400
SPINE_PORTS = 10
HEADROOM_OK = 0.75

DEVICES = {
    "spine1": {"role": "spine", "vendor": "arista", "nos": "EOS 4.31", "asn": 65001},
    "spine2": {"role": "spine", "vendor": "juniper", "nos": "Junos 23.4", "asn": 65001},
    "spine3": {"role": "spine", "vendor": "cisco", "nos": "NX-OS 10.3", "asn": 65001},
    "spine4": {"role": "spine", "vendor": "sonic", "nos": "SONiC 202311", "asn": 65001},
    "leaf1": {"role": "leaf", "vendor": "arista", "nos": "EOS 4.31", "asn": 65101},
    "leaf2": {"role": "leaf", "vendor": "arista", "nos": "EOS 4.31", "asn": 65102},
    "leaf3": {"role": "leaf", "vendor": "juniper", "nos": "Junos 23.4", "asn": 65103},
    "leaf4": {"role": "leaf", "vendor": "sonic", "nos": "SONiC 202311", "asn": 65104},
    "leaf5": {"role": "leaf", "vendor": "cisco", "nos": "NX-OS 10.3", "asn": 65105},
    "leaf6": {"role": "leaf", "vendor": "sonic", "nos": "SONiC 202311", "asn": 65106},
    "border1": {"role": "border", "vendor": "juniper", "nos": "Junos 23.4", "asn": 65201},
    "border2": {"role": "border", "vendor": "juniper", "nos": "Junos 23.4", "asn": 65202},
}
SPINES = [d for d, v in DEVICES.items() if v["role"] == "spine"]
LEAVES = [d for d, v in DEVICES.items() if v["role"] != "spine"]
PAIRS = {"leaf1": "leaf2", "leaf2": "leaf1", "leaf3": "leaf4", "leaf4": "leaf3", "border1": "border2", "border2": "border1"}
SPINE_EXTRA_PORTS = {"spine1": 0, "spine2": 0, "spine3": 1, "spine4": 0}

TENANTS = {
    "t-pretrain": {"name": "Pretraining cluster", "quiet": ("02:00", "06:00"), "why": "between training runs"},
    "t-serving": {"name": "Inference serving", "quiet": ("03:00", "07:00"), "why": "lowest request rate"},
    "t-hpc": {"name": "HPC batch", "quiet": ("00:00", "06:00"), "why": "nightly batch is idle"},
    "t-research": {"name": "Research sandbox", "quiet": ("01:00", "09:00"), "why": "no scheduled jobs"},
    "t-edge": {"name": "Storage and internet edge", "quiet": ("03:00", "05:00"), "why": "backups finished"},
}
DEMAND = {
    "leaf1": {"t-pretrain": 700}, "leaf2": {"t-pretrain": 650},
    "leaf3": {"t-serving": 500, "t-research": 150}, "leaf4": {"t-serving": 1000},
    "leaf5": {"t-hpc": 600}, "leaf6": {"t-research": 400},
    "border1": {"t-edge": 500}, "border2": {"t-edge": 500},
}


def hm(text: str) -> int:
    h, m = text.split(":")
    return int(h) * 60 + int(m)


def fmt(minutes: int) -> str:
    return f"{minutes // 60 % 24:02d}:{minutes % 60:02d}"


def link_id(leaf: str, spine: str) -> str:
    return f"{leaf}-{spine}"


def links() -> dict[str, dict]:
    out = {}
    for leaf in LEAVES:
        for i, spine in enumerate(SPINES, 1):
            lid = link_id(leaf, spine)
            out[lid] = {"id": lid, "leaf": leaf, "spine": spine, "gbps": LINK_GBPS, "optic": "400G-DR4",
                        "leaf_port": 28 + i, "spine_port": LEAVES.index(leaf) + 1}
    return out


LINKS = links()


def spine_ports_free(spine: str) -> int:
    used = sum(1 for lk in LINKS.values() if lk["spine"] == spine) + SPINE_EXTRA_PORTS[spine]
    return SPINE_PORTS - used


def tenant_leaves(tenant: str) -> list[str]:
    return [lf for lf, d in DEMAND.items() if tenant in d]


def baseline_util() -> dict[str, float]:
    return {lf: round(sum(DEMAND[lf].values()) / (LINK_GBPS * len(SPINES)), 3) for lf in DEMAND}


def resolve_ref(ref: str) -> dict | None:
    kind, _, key = ref.partition(":")
    if kind == "link" and key in LINKS:
        return {"ref": ref, **LINKS[key]}
    if kind == "device" and key in DEVICES:
        return {"ref": ref, "name": key, **DEVICES[key]}
    if kind == "tenant" and key in TENANTS:
        return {"ref": ref, "id": key, **TENANTS[key], "leaves": tenant_leaves(key)}
    if kind == "util" and key in DEMAND:
        return {"ref": ref, "leaf": key, "demand_gbps": sum(DEMAND[key].values()), "uplink_gbps": LINK_GBPS * len(SPINES),
                "baseline_util": baseline_util()[key]}
    if kind == "ports" and key in SPINES:
        return {"ref": ref, "spine": key, "total": SPINE_PORTS, "free": spine_ports_free(key)}
    return None
