"""Two-tier Clos sizing, lossless Ethernet thresholds and the switch configuration that follows from them."""
from __future__ import annotations

import math
from dataclasses import dataclass

GPUS_PER_SERVER = 8
MTU_BYTES = 4200
FIBRE_US_PER_M = 0.005


@dataclass(frozen=True)
class Requirement:
    gpus: int = 512
    nic_gbps: int = 400
    radix: int = 64
    oversubscription: float = 1.0
    cable_m: int = 100
    buffer_mb: int = 64


class DesignError(ValueError):
    pass


def size(req: Requirement) -> dict:
    """Rail-optimised leaf/spine: every port runs at the NIC speed, GPU n of each server lands on rail n."""
    down = int(req.radix * req.oversubscription / (1 + req.oversubscription))
    down -= down % GPUS_PER_SERVER
    up = req.radix - int(req.radix * req.oversubscription / (1 + req.oversubscription))
    if down < GPUS_PER_SERVER:
        raise DesignError("The switch radix is too small for one server per leaf group.")
    servers = math.ceil(req.gpus / GPUS_PER_SERVER)
    leaves = GPUS_PER_SERVER * math.ceil(servers / down)
    spines = up
    if leaves > req.radix:
        limit = req.radix * down // GPUS_PER_SERVER * GPUS_PER_SERVER
        raise DesignError(
            f"{req.gpus} GPUs need {leaves} leaf switches, more than a {req.radix}-port spine can reach. "
            f"Two tiers stop near {limit} GPUs here: use a larger radix or add a third tier."
        )
    fabric_links = leaves * up
    server_links = servers * GPUS_PER_SERVER
    return {
        "servers": servers,
        "gpus": servers * GPUS_PER_SERVER,
        "leaves": leaves,
        "spines": spines,
        "downlinks_per_leaf": down,
        "uplinks_per_leaf": up,
        "server_links": server_links,
        "fabric_links": fabric_links,
        "transceivers": 2 * (server_links + fabric_links),
        "effective_oversubscription": round(min(down, req.gpus / leaves) / up, 2),
    }


def lossless(req: Requirement) -> dict:
    bytes_per_us = req.nic_gbps * 1000 / 8
    one_way_us = req.cable_m * FIBRE_US_PER_M
    pause_response_us = 1.0
    headroom = int(bytes_per_us * (2 * one_way_us + pause_response_us) + 2 * MTU_BYTES)
    headroom_total_mb = headroom * req.radix / 1e6
    rtt_us = 4 * one_way_us + 4.0
    bdp = bytes_per_us * rtt_us
    return {
        "priority": 3,
        "headroom_bytes_per_port": headroom,
        "headroom_total_mb": round(headroom_total_mb, 1),
        "buffer_mb": req.buffer_mb,
        "shared_left_mb": round(req.buffer_mb - headroom_total_mb, 1),
        "headroom_fits": headroom_total_mb < 0.5 * req.buffer_mb,
        "ecn_kmin_kb": int(bdp * 0.4 / 1000),
        "ecn_kmax_kb": int(bdp * 1.6 / 1000),
        "pfc_xoff_kb": int(bdp * 4 / 1000),
    }


def switch_config(req: Requirement, plan: dict, rails: int = GPUS_PER_SERVER) -> dict:
    """OpenConfig-shaped leaf 1 configuration. Illustrative: paths are abbreviated, not a vendor's full model."""
    ll = lossless(req)
    return {
        "system": {"hostname": "leaf-r0-01"},
        "bgp": {
            "global": {"as": 65001, "router-id": "10.0.0.1", "ecmp-max-paths": plan["uplinks_per_leaf"]},
            "neighbors": [
                {"address": f"10.1.{i}.0", "peer-as": 65000, "description": f"spine-{i + 1:02d}",
                 "afi-safi": ["IPV4_UNICAST", "L2VPN_EVPN"], "bfd": True}
                for i in range(plan["spines"])
            ],
        },
        "evpn-vxlan": {"vni": 10010, "rail": 0, "rails-total": rails, "anycast-gateway": "10.200.0.1/24"},
        "qos": {
            "trust": "dscp",
            "rdma-class": {"dscp": 26, "priority": ll["priority"], "pfc": True,
                           "pfc-xoff-kb": ll["pfc_xoff_kb"], "headroom-bytes": ll["headroom_bytes_per_port"],
                           "ecn": {"min-kb": ll["ecn_kmin_kb"], "max-kb": ll["ecn_kmax_kb"], "max-probability": 0.1}},
            "cnp-class": {"dscp": 48, "scheduler": "strict"},
        },
        "interfaces": [{"name": f"eth1/{p + 1}", "speed-gbps": req.nic_gbps, "mtu": 9216,
                        "role": "server" if p < plan["downlinks_per_leaf"] else "uplink"}
                       for p in range(req.radix)],
    }
