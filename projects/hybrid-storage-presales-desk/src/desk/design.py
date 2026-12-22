"""Sizing and 3-year cost. Prices are round illustrative planning figures in USD per TB-month, editable, not vendor quotes."""

from .model import Discovery

PRICES = {
    "aws": {"object": ("Amazon S3 Standard", 23.0), "archive": ("Amazon S3 Glacier tiers", 4.0), "file": ("Amazon FSx", 90.0)},
    "azure": {"object": ("Azure Blob hot", 21.0), "archive": ("Azure Blob cold/archive", 3.6), "file": ("Azure NetApp Files / Azure Files", 120.0)},
    "gcp": {"object": ("Cloud Storage Standard", 23.0), "archive": ("Cloud Storage Coldline/Archive", 4.0), "file": ("Filestore", 160.0)},
    "oci": {"object": ("OCI Object Storage", 26.0), "archive": ("OCI Archive Storage", 2.6), "file": ("OCI File Storage", 110.0)},
}
SCALE_OUT_PER_TB_MONTH = 28.0
PROTECTION_OVERHEAD = 1.35
FILL_CEILING = 0.80


def required_tb(d: Discovery, years: int) -> float:
    return d.capacity_tb * (1 + (d.growth_pct or 0) / 100) ** years


def transfer_hours(tb: float, gbps: float, efficiency: float = 0.7) -> float:
    return tb * 8_000 / (gbps * efficiency) / 3600


def design(d: Discovery, prices: dict | None = None) -> dict:
    if d.capacity_tb is None or d.hot_pct is None or not d.protocols:
        raise ValueError("capacity, hot share and protocols are needed before a design")
    p = PRICES[d.cloud] | (prices or {})
    hot = d.hot_pct / 100
    avg_tb = [(required_tb(d, y) + required_tb(d, y + 1)) / 2 for y in range(3)]
    file_needed = bool({"NFS", "SMB"} & set(d.protocols))
    sites = d.sites or 1

    def cost(rate_per_tb: float) -> float:
        return round(sum(t * rate_per_tb * 12 for t in avg_tb))

    options = []
    native_rate = hot * p["file" if file_needed else "object"][1] + (1 - hot) * p["archive" if d.workload == "backup_archive" else "object"][1]
    options.append({
        "id": "cloud-native", "name": "Cloud-native services",
        "parts": [p["file" if file_needed else "object"][0] + " for active data", p["archive" if d.workload == "backup_archive" else "object"][0] + " for the rest"],
        "cost_3y": cost(native_rate),
        "fits": [] if not file_needed or sites == 1 else [f"{sites} sites would read one cloud region over the WAN: no single namespace at the edge"],
    })
    edge_tb = required_tb(d, 3) * hot * PROTECTION_OVERHEAD / FILL_CEILING
    hybrid_rate = hot * SCALE_OUT_PER_TB_MONTH * PROTECTION_OVERHEAD / FILL_CEILING + (1 - hot) * p["object"][1]
    options.append({
        "id": "hybrid", "name": "Hybrid scale-out file and object with cloud tier",
        "parts": [f"Scale-out cluster for active data ({edge_tb:,.0f} TB raw at year 3)", p["object"][0] + " as the capacity tier", "One namespace over " + ", ".join(d.protocols)],
        "cost_3y": cost(hybrid_rate), "fits": [],
    })
    onprem_tb = required_tb(d, 3) * PROTECTION_OVERHEAD / FILL_CEILING
    options.append({
        "id": "on-prem", "name": "Scale-out on premises only",
        "parts": [f"One cluster, {onprem_tb:,.0f} TB raw at year 3", "Second cluster for disaster recovery"],
        "cost_3y": round(onprem_tb * SCALE_OUT_PER_TB_MONTH * 36 * 2),
        "fits": [f"No use of the customer's {d.cloud.upper()} commitment"],
    })
    viable = [o for o in options if not o["fits"]] or options
    pick = min(viable, key=lambda o: o["cost_3y"])
    risks = []
    if d.link_gbps and d.daily_change_tb is not None:
        ship = transfer_hours(d.daily_change_tb, d.link_gbps)
        if d.rpo_hours and ship > 24:
            risks.append(f"A day of change takes {ship:.0f} h to replicate on {d.link_gbps:g} Gbps: replication never catches up.")
    if d.link_gbps and d.restore_tb and d.rto_hours:
        h = transfer_hours(d.restore_tb, d.link_gbps)
        if h > d.rto_hours:
            risks.append(f"Restoring {d.restore_tb:g} TB over the WAN takes {h:.0f} h against a {d.rto_hours:g} h RTO: restore from a local snapshot or a standby cluster.")
    if d.read_gbps and d.link_gbps and pick["id"] == "cloud-native" and d.read_gbps * 8 > d.link_gbps:
        risks.append(f"Reading {d.read_gbps:g} GB/s from the cloud needs {d.read_gbps * 8:g} Gbps; the link is {d.link_gbps:g} Gbps.")
    lifecycle = [f"Active: files read in the last 90 days, about {d.hot_pct:g}% of data",
                 "Capacity: older files tier to object storage and stay visible in the namespace",
                 f"Retention: immutable snapshots, kept {d.retention_years or 1:g} years, deletion needs a second approver"]
    dr = [f"Replicate changed blocks to {PRICES[d.cloud]['object'][0]} in a second region on a schedule inside the {d.rpo_hours or 24:g} h RPO",
          "Fail over by repointing the share name; rehearse twice a year"]
    return {"capacity_tb": {f"year{y}": round(required_tb(d, y)) for y in (0, 1, 3)}, "options": options, "recommended": pick["id"], "risks": risks,
            "lifecycle": lifecycle, "dr": dr, "assumptions": {"prices_per_tb_month": {k: {"service": v[0], "usd": v[1]} for k, v in p.items()},
            "scale_out_per_tb_month": SCALE_OUT_PER_TB_MONTH, "protection_overhead": PROTECTION_OVERHEAD, "fill_ceiling": FILL_CEILING,
            "note": "Illustrative planning prices; egress, requests and discounts are not included."}}
