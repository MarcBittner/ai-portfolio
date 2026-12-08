"""Fabric layout and the NetBox-shaped declared state. Observed state (LLDP, firmware) is built per incident."""
from __future__ import annotations

SPINES = ["SP-1", "SP-2"]
LEAVES = ["LF-1", "LF-2", "LF-3", "LF-4"]
GPUS_PER_HOST = 8
FIRMWARE_TARGET = "4.31.2"
HOSTS = {f"GN-{i:02d}": LEAVES[(i - 1) // 2] for i in range(1, 9)}


def hosts_of(leaf: str) -> list[str]:
    return [h for h, lf in HOSTS.items() if lf == leaf]


def next_leaf(leaf: str) -> str:
    return LEAVES[(LEAVES.index(leaf) + 1) % len(LEAVES)]


def link_devices(link: str) -> list[str]:
    return link.split("~")


def is_uplink(link: str) -> bool:
    return link.split("~")[1] in SPINES


def leaf_of(link: str) -> str:
    a, b = link.split("~")
    return a if a in LEAVES else b


def sibling(link: str) -> str | None:
    if not is_uplink(link):
        return None
    leaf, spine = link.split("~")
    return f"{leaf}~{SPINES[1 - SPINES.index(spine)]}"


def leaf_port(host: str) -> str:
    return f"Eth1/{1 + (int(host[3:]) + 1) % 2}"


def declared() -> dict:
    devices: dict[str, dict] = {}
    for s in SPINES:
        devices[s] = {"role": "spine", "model": "Ethernet 64x400G", "firmware_target": FIRMWARE_TARGET}
    for lf in LEAVES:
        devices[lf] = {"role": "leaf", "model": "Ethernet 32x400G", "firmware_target": FIRMWARE_TARGET,
                       "rack": f"B{LEAVES.index(lf) + 1}"}
    for h, lf in HOSTS.items():
        devices[h] = {"role": "gpu-node", "model": "8-GPU server", "gpus": GPUS_PER_HOST,
                      "rack": f"B{LEAVES.index(lf) + 1}"}
    cables = []
    for h, lf in HOSTS.items():
        cables.append({"id": f"{h}~{lf}", "a": f"{lf}:{leaf_port(h)}", "b": f"{h}:eth0", "speed_g": 400,
                       "status": "connected", "custom_fields": {}})
    for lf in LEAVES:
        for s in SPINES:
            cables.append({"id": f"{lf}~{s}", "a": f"{lf}:Eth1/{31 + SPINES.index(s)}",
                           "b": f"{s}:Eth1/{LEAVES.index(lf) + 1}", "speed_g": 400, "status": "connected",
                           "custom_fields": {}})
    return {"source": "NetBox-shaped synthetic export", "devices": devices, "cables": cables}


def observed_from(decl: dict) -> dict:
    return {"source": "synthetic LLDP table and device inventory",
            "firmware": {d: v["firmware_target"] for d, v in decl["devices"].items() if "firmware_target" in v},
            "links": [{"a": c["a"], "b": c["b"], "speed_g": c["speed_g"], "oper": "up"} for c in decl["cables"]]}
