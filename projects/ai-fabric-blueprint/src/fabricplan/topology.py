"""Sizes the GPU backend fabric and the frontend fabric for one site."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass

GPUS_PER_SERVER = 8


@dataclass(frozen=True)
class Platform:
    key: str
    label: str
    transport: str  # "infiniband" or "rocev2"
    radix: int
    speed: int
    switch: str
    nic: str


PLATFORMS = {
    p.key: p
    for p in [
        Platform("ib-ndr", "InfiniBand NDR, 64 x 400G", "infiniband", 64, 400,
                 "NVIDIA Quantum-2 QM9700", "ConnectX-7 400G"),
        Platform("ib-xdr", "InfiniBand XDR, 144 x 800G", "infiniband", 144, 800,
                 "NVIDIA Quantum-X800 Q3400", "ConnectX-8 800G"),
        Platform("roce-400", "RoCEv2 Ethernet, 128 x 400G", "rocev2", 128, 400,
                 "Tomahawk 5-class, 64 x 800G split to 128 x 400G", "ConnectX-7 400G"),
        Platform("roce-800", "RoCEv2 Ethernet, 64 x 800G", "rocev2", 64, 800,
                 "Tomahawk 5-class, 64 x 800G", "ConnectX-8 800G"),
    ]
}


@dataclass(frozen=True)
class Spec:
    gpus: int = 1024
    platform: str = "roce-400"
    design: str = "rail"  # "rail" or "fat-tree"
    oversub: int = 1
    host_run_m: int = 30
    uplink_run_m: int = 100

    def __post_init__(self) -> None:
        if self.platform not in PLATFORMS:
            raise ValueError(f"unknown platform {self.platform!r}")
        if self.design not in ("rail", "fat-tree"):
            raise ValueError("design must be 'rail' or 'fat-tree'")
        if self.oversub not in (1, 2, 3):
            raise ValueError("oversubscription must be 1, 2 or 3")
        if not GPUS_PER_SERVER <= self.gpus <= 16384:
            raise ValueError("GPU count must be between 8 and 16384")
        if not (1 <= self.host_run_m <= 500 and 1 <= self.uplink_run_m <= 2000):
            raise ValueError("cable run is out of range")


@dataclass(frozen=True)
class Fabric:
    spec: Spec
    servers: int
    down: int
    up: int
    servers_per_unit: int
    leaves: int
    tiers: int
    pods: int
    leaves_per_pod: int
    spines_per_pod: int
    links_per_leaf_spine: int
    core_group: int
    cores: int

    @property
    def platform(self) -> Platform:
        return PLATFORMS[self.spec.platform]

    @property
    def spines(self) -> int:
        return self.pods * self.spines_per_pod


def divisors(n: int) -> list[int]:
    return [d for d in range(1, n + 1) if n % d == 0]


def size(spec: Spec) -> Fabric:
    p = PLATFORMS[spec.platform]
    servers = math.ceil(spec.gpus / GPUS_PER_SERVER)
    down = p.radix * spec.oversub // (1 + spec.oversub)
    down -= down % GPUS_PER_SERVER
    up = min(p.radix - down, down)
    if spec.design == "rail":
        # one leaf per rail: each leaf takes one NIC from `down` servers
        per_unit, unit_leaves = down, GPUS_PER_SERVER
    else:
        per_unit, unit_leaves = down // GPUS_PER_SERVER, 1
    leaves = math.ceil(servers / per_unit) * unit_leaves

    if leaves <= p.radix:
        tiers, pods, per_pod = 2, 1, leaves
        spines = next(s for s in divisors(up) if leaves * up // s <= p.radix and leaves * (up // s) <= p.radix)
        links, group, cores = up // spines, 0, 0
    else:
        tiers = 3
        per_pod = p.radix // 2 // unit_leaves * unit_leaves
        pods = math.ceil(leaves / per_pod)
        if pods > p.radix:
            raise ValueError(f"{spec.gpus} GPUs does not fit three tiers of this switch; choose a larger radix")
        spines, links = up, 1
        group = next(g for g in divisors(per_pod) if pods * per_pod // g <= p.radix)
        cores = spines * group
    return Fabric(spec, servers, down, up, per_unit, leaves, tiers, pods, per_pod, spines, links, group, cores)


def summary(f: Fabric) -> dict:
    p = f.platform
    ratio = f.down / f.up
    return {
        **asdict(f.spec),
        "platform_label": p.label,
        "transport": p.transport,
        "switch": p.switch,
        "nic": p.nic,
        "servers": f.servers,
        "gpus_built": f.servers * GPUS_PER_SERVER,
        "tiers": f.tiers,
        "pods": f.pods,
        "leaves": f.leaves,
        "spines": f.spines,
        "cores": f.cores,
        "switches": f.leaves + f.spines + f.cores,
        "leaf_down": f.down,
        "leaf_up": f.up,
        "true_oversub": round(ratio, 2),
        "gbps_across_spine": round(p.speed / max(ratio, 1.0)),
        "unit_gpus": f.servers_per_unit * GPUS_PER_SERVER,
        "same_rail_hops": 1,
        "worst_hops": 3 if f.tiers == 2 else 5,
        "fabric_links": fabric_links(f),
    }


def fabric_links(f: Fabric) -> int:
    links = f.leaves * f.up
    if f.tiers == 3:
        links += f.spines * f.leaves_per_pod
    return links


def compare(spec: Spec) -> list[dict]:
    """The same site built every other way, so the choice is made on numbers."""
    rows = []
    for design in ("rail", "fat-tree"):
        for oversub in (1, 2, 3):
            alt = Spec(**{**asdict(spec), "design": design, "oversub": oversub})
            s = summary(size(alt))
            rows.append({
                "design": design, "oversub": s["true_oversub"], "switches": s["switches"], "tiers": s["tiers"],
                "fabric_links": s["fabric_links"], "gbps_across_spine": s["gbps_across_spine"],
                "unit_gpus": s["unit_gpus"], "chosen": design == spec.design and oversub == spec.oversub,
            })
    return rows


def growth(spec: Spec) -> list[dict]:
    """One unit to many pods, with the same switch and design."""
    first = size(spec)
    unit = first.servers_per_unit * GPUS_PER_SERVER
    unit_leaves = GPUS_PER_SERVER if spec.design == "rail" else 1
    pod = first.platform.radix // 2 // unit_leaves * unit_leaves // unit_leaves * unit
    steps = sorted({unit, pod, 2 * unit_two_tier_max(first), 1024, 4096, 16384, spec.gpus})
    rows = []
    for gpus in steps:
        if not GPUS_PER_SERVER <= gpus <= 16384:
            continue
        try:
            s = summary(size(Spec(**{**asdict(spec), "gpus": gpus})))
        except ValueError:
            continue
        rows.append({k: s[k] for k in ("gpus_built", "tiers", "pods", "leaves", "spines", "cores", "switches")}
                    | {"chosen": gpus == spec.gpus})
    return rows


def unit_two_tier_max(f: Fabric) -> int:
    unit_leaves = GPUS_PER_SERVER if f.spec.design == "rail" else 1
    return f.platform.radix // unit_leaves * f.servers_per_unit * GPUS_PER_SERVER


def reasons(f: Fabric) -> list[str]:
    s = summary(f)
    out = []
    if f.spec.design == "rail":
        out.append(
            f"Rail-optimized: GPU n of every server lands on leaf n, so same-rail traffic in a unit of "
            f"{s['unit_gpus']} GPUs crosses 1 switch. The price is that every server cable leaves its rack."
        )
    else:
        out.append(
            f"Fat-tree with all 8 NICs of a server on one leaf: a leaf holds {f.servers_per_unit} servers, so "
            f"almost all collective traffic crosses the spine. Cabling is shorter and simpler to check."
        )
    if f.down == f.up:
        out.append("1:1: each GPU keeps its full line rate across the spine, which all-reduce in training needs.")
    else:
        out.append(
            f"{s['true_oversub']}:1: each GPU keeps {s['gbps_across_spine']}G across the spine. Acceptable for "
            f"inference that stays inside a unit; a job spread over units will feel it."
        )
    if f.platform.transport == "infiniband":
        out.append(
            "InfiniBand: flow control is credit-based and a subnet manager (UFM) computes the routes. "
            "You run a second, separate operational skill set next to Ethernet."
        )
    else:
        out.append(
            "RoCEv2: one Ethernet skill set and eBGP to every leaf. Lossless behaviour is yours to build: "
            "PFC and ECN must be right on every switch and NIC."
        )
    out.append(
        f"{f.tiers} tiers: " + (
            f"{f.leaves} leaves fit on {f.platform.radix}-port spines; worst path is 3 switches."
            if f.tiers == 2 else
            f"{f.leaves} leaves exceed a {f.platform.radix}-port spine, so the site becomes {f.pods} pods "
            f"under a core layer; worst path is 5 switches."
        )
    )
    return out
