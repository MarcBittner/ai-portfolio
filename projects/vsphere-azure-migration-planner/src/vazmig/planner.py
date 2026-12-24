"""Put the pieces together for one request."""

from __future__ import annotations

from . import assess, iac, network, runbook, waves
from .data import CLUSTER, VLANS
from .model import InventoryError, parse
from .model import network as vnet_of


def build(csv_text: str, vnet_cidr: str, mbps: int, wave_size: int, holds: list[str]) -> dict:
    vms = parse(csv_text)
    vnet = vnet_of(vnet_cidr)
    unknown = set(holds) - {v.name for v in vms}
    if unknown:
        raise InventoryError(f"not in the inventory: {', '.join(sorted(unknown))}")
    results = [assess.assess(v, set(holds)) for v in vms]
    targets = {a.name: a.target for a in results}
    by_name = {v.name: v for v in vms}
    vlans = {k: c for k, c in VLANS.items() if k == "users" or any(v.vlan == k for v in vms)}
    subnets = network.plan_subnets(vnet)
    clashes = network.overlaps(vnet, vlans)
    plan = waves.plan(vms, results, wave_size)
    moved: set[str] = set()
    for wave in plan:
        moved.update(wave["machines"])
        state = {n: (t if n in moved or t == "retire" else "stay") for n, t in targets.items()}
        wave["crossing"] = [f for f in network.flows(vms, state) if f["crosses"]]
        wave["script"] = runbook.script(wave, vms, targets) if wave["number"] else ""
    move_gb = sum(by_name[a.name].disk_gb for a in results if a.target in ("azure-vm", "azure-files"))
    link = network.link(move_gb, mbps)
    terraform = ""
    if not clashes:
        rules = iac.nsg_rules(vms, targets, subnets, vlans)
        has_files = any(a.target == "azure-files" for a in results)
        terraform = iac.terraform(vnet, subnets, rules, vlans, link["kind"], has_files)
    counts = {t: sum(1 for a in results if a.target == t) for t in assess.TARGETS}
    return {
        "labels": assess.TARGETS,
        "counts": counts,
        "monthly_usd": sum(a.monthly_usd for a in results),
        "machines": [vars(a) | {"os": by_name[a.name].os, "vcpu": by_name[a.name].vcpu, "ram_gb": by_name[a.name].ram_gb}
                     for a in results],
        "waves": plan,
        "vlans": vlans,
        "subnets": subnets,
        "clashes": clashes,
        "link": link,
        "cluster": assess.cluster_after(vms, results, CLUSTER["hosts"], CLUSTER["cores_per_host"], CLUSTER["ram_gb_per_host"]),
        "terraform": terraform,
    }


def wave_facts(plan: dict, number: int) -> str:
    wave = next((w for w in plan["waves"] if w["number"] == number), None)
    if wave is None:
        raise InventoryError(f"there is no wave {number}")
    gates = "; ".join(g.rstrip(".") for g in wave["gates"]) or "none"
    chatty = [f"{f['from']} to {f['to']} ({f['protocol']})" for f in wave["crossing"] if f["chatty"]]
    return (f"{wave['title']} moves {', '.join(wave['machines']) or 'nothing'}. Held until cleared: {gates}. "
            f"Chatty connections over the link afterwards: {'; '.join(chatty) or 'none'}.")
