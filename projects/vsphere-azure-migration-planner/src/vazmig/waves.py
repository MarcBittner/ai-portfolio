"""Group machines that chat with each other, order the groups, and hold a wave that is not safe to run."""

from __future__ import annotations

from .assess import Assessment
from .model import VM
from .network import CHATTY, CLOUD


def groups(vms: list[VM], targets: dict[str, str]) -> list[list[VM]]:
    moving = {v.name: v for v in vms if targets[v.name] in ("azure-vm", "azure-files")}
    parent = {n: n for n in moving}

    def find(n: str) -> str:
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    for v in moving.values():
        for dest, port in v.flows:
            if dest in moving and port in CHATTY:
                parent[find(v.name)] = find(dest)
    out: dict[str, list[VM]] = {}
    for name, v in moving.items():
        out.setdefault(find(name), []).append(v)
    return list(out.values())


def plan(vms: list[VM], results: list[Assessment], max_size: int) -> list[dict]:
    targets = {a.name: a.target for a in results}
    by_name = {a.name: a for a in results}
    foundation = [a.name for a in results if a.target == "rebuild"]
    def held(group: list[VM]) -> bool:
        return any(by_name[v.name].warnings or any(targets[d] == "stay" and p in CHATTY for d, p in v.flows)
                   or any(targets[s.name] == "stay" and d == v.name and p in CHATTY for s in vms for d, p in s.flows)
                   for v in group)

    ordered = sorted(groups(vms, targets), key=lambda g: (held(g), len(g) > 1, sum(v.disk_gb for v in g), g[0].name))
    buckets: list[list[VM]] = []
    last = False
    for group in ordered:
        if buckets and held(group) == last and len(buckets[-1]) + len(group) <= max_size:
            buckets[-1].extend(group)
        else:
            buckets.append(list(group))
        last = held(group)
    waves = [{"number": 0, "title": "Foundation", "machines": foundation, "gates": [], "oversize": False}]
    for i, bucket in enumerate(buckets, start=1):
        names = [v.name for v in bucket]
        gates = [f"{n}: {w}" for n in names for w in by_name[n].warnings]
        # A chatty flow to a machine that stays behind would run over the WAN after cutover.
        gates += [f"{v.name} talks {CHATTY[p]} to {d}, which stays on vSphere. Measure the delay over the link first."
                  for v in bucket for d, p in v.flows if targets[d] not in CLOUD and targets[d] != "retire" and p in CHATTY]
        gates += [f"{v.name} stays on vSphere and talks {CHATTY[p]} to {d}, which moves here. "
                  "Measure the delay over the link first."
                  for v in vms if targets[v.name] == "stay" for d, p in v.flows if d in names and p in CHATTY]
        waves.append({"number": i, "title": "Pilot" if i == 1 else f"Wave {i}", "machines": names, "gates": gates,
                      "oversize": len(names) > max_size})
    return waves
