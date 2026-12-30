"""Grows a made-up CFD cluster rung by rung and names what breaks. A planning model, not a measurement."""
from dataclasses import dataclass
from itertools import product
from math import ceil, log2

from pydantic import BaseModel, Field

LEAF_NODES = 32
SPINE_OVERSUBSCRIPTION = 3
AWS_RESERVED_IPS = 5
OTHER_IPS = 4
VARIABLES = 10
HALO_EXCHANGES_PER_STEP = 200
REDUCTIONS_PER_STEP = 600
LATENCY_S = 20e-6
FIELDS_PER_CHECKPOINT = 8
SUBNETS = (24, 23, 22, 21)
# (GiB, MB/s per TiB, example USD per GiB-month)
STORAGE = tuple((gib, per, price) for gib in (4800, 9600, 19200)
                for per, price in ((250, 0.21), (500, 0.34), (1000, 0.60)))


class Cluster(BaseModel):
    nodes_now: int = Field(50, ge=2, le=2000)
    nodes_target: int = Field(250, ge=2, le=2000)
    cores_per_node: int = Field(96, ge=2, le=512)
    nic_gbit: float = Field(100, gt=0, le=800)
    node_hour_usd: float = Field(2.88, gt=0, le=200)
    cells_million: float = Field(60, gt=0, le=2000)
    nodes_per_job: int = Field(8, ge=1, le=512)
    steps_per_job: int = Field(4000, ge=1, le=10_000_000)
    core_us_per_cell: float = Field(20, gt=0, le=10_000)
    bytes_per_cell: int = Field(500, ge=8, le=100_000)
    checkpoint_every_steps: int = Field(400, ge=1, le=1_000_000)
    new_files_per_day_million: float = Field(5, gt=0, le=10_000)
    subnet_prefix: int = Field(24, ge=16, le=28)
    vcpu_quota: int = Field(6400, ge=1, le=10_000_000)
    storage_gib: int = Field(4800, ge=1200, le=1_000_000)
    storage_mb_per_tib: int = Field(250, ge=125, le=1000)
    placement_group: bool = False
    collated_output: bool = False


def storage_gbs(c: Cluster) -> float:
    return c.storage_gib / 1024 * c.storage_mb_per_tib / 1000


def storage_month_usd(gib: int, per: int) -> float:
    price = {125: 0.145, 250: 0.21, 500: 0.34, 1000: 0.60}
    return gib * price[min(price, key=lambda k: abs(k - per))]


@dataclass
class Gate:
    key: str
    name: str
    ok: bool
    value: str
    limit: str


def rung(c: Cluster, nodes: int) -> dict:
    jobs = nodes // c.nodes_per_job
    ranks = c.nodes_per_job * c.cores_per_node
    cells = c.cells_million * 1e6
    compute = cells / ranks * c.core_us_per_cell * 1e-6

    cross = 0.0 if c.placement_group or nodes <= LEAF_NODES else 1 - LEAF_NODES / nodes
    if c.nodes_per_job == 1:
        halo = reduce = 0.0
    else:
        bandwidth = c.nic_gbit * 1e9 / 8 / (1 + cross * (SPINE_OVERSUBSCRIPTION - 1))
        faces = 6 * (cells / c.nodes_per_job) ** (2 / 3)
        halo = faces * VARIABLES * 8 * HALO_EXCHANGES_PER_STEP / bandwidth
        reduce = REDUCTIONS_PER_STEP * log2(ranks) * LATENCY_S
    step = compute + halo + reduce
    efficiency = compute / step

    size_gb = cells * c.bytes_per_cell / 1e9
    interval = step * c.checkpoint_every_steps
    demand = jobs * size_gb / interval
    supply = storage_gbs(c)
    load = demand / supply
    wait = 1 + min(load, 0.98) / (2 * (1 - min(load, 0.98)))
    stall = size_gb / supply * wait
    stall_share = stall / (interval + stall)

    files = FIELDS_PER_CHECKPOINT * (1 if c.collated_output else ranks)
    files_day = jobs * files / (interval + stall) * 86400 / 1e6

    need_ips = nodes + OTHER_IPS
    have_ips = 2 ** (32 - c.subnet_prefix) - AWS_RESERVED_IPS
    need_vcpu = nodes * c.cores_per_node

    hours = c.steps_per_job * step / (1 - stall_share) / 3600
    gates = [
        Gate("ips", "Subnet addresses", need_ips <= have_ips, f"{need_ips} needed", f"{have_ips} in a /{c.subnet_prefix}"),
        Gate("quota", "Cloud vCPU quota", need_vcpu <= c.vcpu_quota, f"{need_vcpu:,} needed", f"{c.vcpu_quota:,} granted"),
        Gate("network", "Parallel efficiency", efficiency >= 0.70, f"{efficiency:.0%}", "at least 70%"),
        Gate("storage", "Time stalled on checkpoints", load < 1 and stall_share <= 0.05,
             f"{stall_share:.1%} ({demand:.2f} of {supply:.2f} GB/s)", "at most 5%"),
        Gate("files", "New files per day", files_day <= c.new_files_per_day_million,
             f"{files_day:.1f} million" if files_day >= 0.1 else f"{files_day * 1e6:,.0f}", f"{c.new_files_per_day_million:g} million"),
    ]
    return {
        "nodes": nodes,
        "go": all(g.ok for g in gates),
        "gates": [g.__dict__ for g in gates],
        "cases_per_day": round(jobs * 24 / hours, 1),
        "usd_per_case": round(hours * c.nodes_per_job * c.node_hour_usd, 2),
        "efficiency": round(efficiency, 3),
    }


def rungs(c: Cluster) -> list[int]:
    low, high = sorted((c.nodes_now, c.nodes_target))
    return sorted({low, high, *range((low // 50 + 1) * 50, high, max(50, ceil((high - low) / 500) * 50))})


def ladder(c: Cluster) -> list[dict]:
    return [rung(c, n) for n in rungs(c)]


def passes(c: Cluster) -> bool:
    return all(r["go"] for r in ladder(c))


def changes(before: Cluster, after: Cluster) -> list[str]:
    out = []
    if after.subnet_prefix != before.subnet_prefix:
        out.append(f"Move compute to a /{after.subnet_prefix} subnet (was /{before.subnet_prefix}); this means a new cluster, so do it first.")
    if after.vcpu_quota != before.vcpu_quota:
        out.append(f"Ask the cloud for {after.vcpu_quota:,} vCPUs (was {before.vcpu_quota:,}); it can take days.")
    if after.placement_group != before.placement_group:
        out.append("Put each job in a cluster placement group, so its traffic stays off the oversubscribed spine.")
    if after.collated_output != before.collated_output:
        out.append("Write one file per field, not one per rank per field (OpenFOAM calls this collated output).")
    if (after.storage_gib, after.storage_mb_per_tib) != (before.storage_gib, before.storage_mb_per_tib):
        extra = storage_month_usd(after.storage_gib, after.storage_mb_per_tib) - storage_month_usd(before.storage_gib, before.storage_mb_per_tib)
        out.append(f"Shared storage {after.storage_gib:,} GiB at {after.storage_mb_per_tib} MB/s per TiB "
                   f"({storage_gbs(after):.1f} GB/s, about ${extra:,.0f} a month more at example prices).")
    return out


def fix(c: Cluster) -> dict:
    """Cheapest storage that passes every rung, with no free change that is not needed."""
    top = max(c.nodes_now, c.nodes_target)
    quota = max(c.vcpu_quota, ceil(top * c.cores_per_node / 1000) * 1000)
    wide = next((p for p in SUBNETS if 2 ** (32 - p) - AWS_RESERVED_IPS >= top + OTHER_IPS and p <= c.subnet_prefix),
                c.subnet_prefix)
    now = (c.storage_gib, c.storage_mb_per_tib)
    stores = [now] + sorted(((g, p) for g, p, _ in STORAGE if g / 1024 * p / 1000 > storage_gbs(c)),
                            key=lambda s: storage_month_usd(*s))
    for gib, per in stores:
        for group, collated in product((c.placement_group, True), (c.collated_output, True)):
            plan = replace_fields(c, storage_gib=gib, storage_mb_per_tib=per, placement_group=group,
                                  collated_output=collated, vcpu_quota=quota, subnet_prefix=wide)
            if passes(plan):
                return {"found": True, "plan": plan.model_dump(), "changes": changes(c, plan)}
    return {"found": False, "plan": c.model_dump(), "changes": []}


def replace_fields(c: Cluster, **kw) -> Cluster:
    return c.model_copy(update=kw)
