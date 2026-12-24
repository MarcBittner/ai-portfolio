"""Azure address plan, the flows that cross the link after each wave, and the link itself."""

from __future__ import annotations

import ipaddress

from .model import VM

CHATTY = {445: "SMB", 1433: "SQL Server", 1521: "Oracle", 5432: "PostgreSQL", 5000: "line data"}
PORTS = {389: "LDAP", 636: "LDAPS", 8443: "HTTPS", 443: "HTTPS", **CHATTY}
CLOUD = {"azure-vm", "azure-files", "rebuild"}


def plan_subnets(vnet: ipaddress.IPv4Network) -> list[dict]:
    blocks = list(vnet.subnets(new_prefix=max(vnet.prefixlen + 2, 24)))
    names = [("app", "snet-app"), ("data", "snet-data"), ("private", "snet-private-endpoints"), ("gateway", "GatewaySubnet")]
    return [{"key": key, "name": name, "cidr": str(block)} for (key, name), block in zip(names, blocks, strict=False)]


def subnet_for(vm: VM, target: str) -> str:
    if target == "azure-files":
        return "private"
    return "data" if vm.role == "sql" else "app"


def overlaps(vnet: ipaddress.IPv4Network, vlans: dict[str, str]) -> list[str]:
    return [f"{vnet} overlaps the on-premises {name} VLAN {cidr}. Routing over the link would break."
            for name, cidr in vlans.items() if vnet.overlaps(ipaddress.ip_network(cidr))]


def flows(vms: list[VM], targets: dict[str, str]) -> list[dict]:
    out = []
    for v in vms:
        for dest, port in v.flows:
            if "retire" in (targets[v.name], targets[dest]):
                continue
            src_cloud, dst_cloud = targets[v.name] in CLOUD, targets[dest] in CLOUD
            if targets[dest] == "rebuild":
                dst_cloud = src_cloud
            out.append({"from": v.name, "to": dest, "port": port, "protocol": PORTS.get(port, f"TCP {port}"),
                        "crosses": src_cloud != dst_cloud, "chatty": port in CHATTY})
    return out


def link(move_gb: float, mbps: int) -> dict:
    usable = mbps * 0.6
    seed_days = move_gb * 8000 / usable / 86400
    daily_gb = move_gb * 0.03
    nightly_hours = daily_gb * 8000 / usable / 3600
    kind = "ExpressRoute" if mbps >= 500 else "VPN Gateway"
    return {"mbps": mbps, "kind": kind, "move_gb": round(move_gb), "seed_days": round(seed_days, 1),
            "nightly_hours": round(nightly_hours, 1), "fits_night": nightly_hours <= 8,
            "assumes": "60% of the link for replication and 3% of the data changing a day"}
