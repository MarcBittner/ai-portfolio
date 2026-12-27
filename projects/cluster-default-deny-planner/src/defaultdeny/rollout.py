"""Which hosts can take the new rules now, and which must first wait for running jobs.

A running srun or MPI rank keeps the ports it picked when it started. Setting a range helps only what starts afterwards.
"""
from .check import stopped
from .cluster import ROLES, Inventory, Job
from .needs import Need
from .nft import Ruleset

HANGS = {"srun-login": "srun", "srun-node": "srun", "mpi-data": "mpi", "mpi-control": "mpi"}


def bridge_needs(inv: Inventory, target: dict[str, Ruleset], old: list[Need]) -> list[Need]:
    """What running jobs may still use and the new rules stop."""
    return [n for n in old if n.picks and not n.id.startswith("service") and stopped(inv, target[n.to], n)[0]]


def _waits(job: Job, host: str, role: str, gone: set[tuple[str, str]]) -> str | None:
    others = [n for n in job.nodes if n != host]
    if host == job.srun_host and others and ("srun", role) in gone:
        return "srun"
    if host in job.nodes and others and ("mpi", role) in gone:
        return "mpi"
    return None


def roll_out(inv: Inventory, jobs: list[Job], lost: list[Need]) -> dict:
    gone = {(HANGS[n.id], n.to) for n in lost if n.id in HANGS}
    held: dict[str, list[tuple[Job, str]]] = {}
    hit = []
    for j in jobs:
        hosts: dict[str, str] = {}
        for h in dict.fromkeys((j.srun_host, *j.nodes)):
            if why := _waits(j, h, inv.role(h) or "", gone):
                hosts[h] = why
                held.setdefault(h, []).append((j, why))
        if hosts:
            hit.append({"id": j.id, "name": j.name, "ends": j.ends, "hosts": list(hosts), "srun": "srun" in hosts.values(),
                        "mpi": "mpi" in hosts.values()})
    groups: dict[tuple, dict] = {}
    for r in ROLES:
        for h in inv.groups[r]:
            mine = held.get(h, [])
            last = max(mine, key=lambda x: (x[0].ends is None, x[0].ends or ""), default=None)
            key = (last is not None, last is not None and last[0].ends is None, (last[0].ends or "") if last else "", last[0].id if last else "")
            groups.setdefault(key, {"hosts": [], "at": last[0].ends if last else None, "job": last[0].id if last else None,
                                    "name": last[0].name if last else None})["hosts"].append(h)
    return {"jobs": len(jobs), "hit": hit, "hosts": [groups[k] for k in sorted(groups)]}
