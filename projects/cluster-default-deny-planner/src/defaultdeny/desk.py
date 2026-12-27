"""One answer for one set of files: does the draft hold, what would, and when can each host take it."""
from .check import doors, judge
from .cluster import ROLES, read_inventory, read_jobs, read_openmpi, read_services, read_slurm
from .faults import Bad
from .needs import list_needs
from .nft import read_rules
from .rollout import bridge_needs, roll_out
from .writer import fixed_ports, write_rules

FILES = {
    "inventory": "inventory.ini", "slurm": "slurm.conf", "openmpi": "openmpi-mca-params.conf", "services": "services.csv",
    "compute": "compute.nft", "login": "login.nft", "controller": "controller.nft", "jobs": "squeue.txt",
}


class Unreadable(Exception):
    def __init__(self, faults: list[dict]):
        super().__init__("Some lines cannot be used.")
        self.faults = faults


def answer(given: dict[str, str]) -> dict:
    faults: list[dict] = []
    text = {k: given.get(k, "").replace("\r\n", "\n").replace("\r", "\n") for k in FILES}

    def read(key: str, how, *more):
        try:
            return how(text[key], *more)
        except Bad as e:
            faults.append({"file": key, "name": FILES[key], "line": e.line, "text": e.text})

    inv = read("inventory", read_inventory)
    slurm, mpi = read("slurm", read_slurm), read("openmpi", read_openmpi)
    draft = {r: read(r, read_rules) for r in ROLES}
    services = read("services", read_services, inv) if inv else None
    jobs = read("jobs", read_jobs, inv) if inv else None
    if faults:
        raise Unreadable(faults)

    old = list_needs(inv, slurm, mpi, services)
    judged, wide = [], []
    for r in ROLES:
        try:
            judged += [judge(inv, draft, n) for n in old if n.to == r]
            wide += doors(inv, {r: draft[r]}, old)
        except Bad as e:
            faults.append({"file": r, "name": FILES[r], "line": e.line, "text": e.text})
    if faults:
        raise Unreadable(faults)
    order = {n.id: i for i, n in enumerate(old)}
    judged.sort(key=lambda x: order[x["id"]])

    new_slurm, new_mpi, added = fixed_ports(text["slurm"], text["openmpi"], [s.ports for s in services])
    new = list_needs(inv, new_slurm, new_mpi, services)
    files = {r: write_rules(inv, r, new) for r in ROLES}
    target = {r: read_rules(files[r]) for r in ROLES}
    lost = bridge_needs(inv, target, old)
    bridged = {r: write_rules(inv, r, new, lost) for r in ROLES}
    over = {r: read_rules(bridged[r]) for r in ROLES}

    named, listed = set(slurm.nodes), set(inv.groups["compute"])
    notes = []
    if missing := sorted(named - listed):
        notes.append(f"slurm.conf names {', '.join(missing[:6])}{' and more' if len(missing) > 6 else ''}, "
                     "which the inventory does not list under compute. The new rules would shut them out.")
    if named and (unused := sorted(listed - named)):
        notes.append(f"The inventory lists {', '.join(unused[:6])}{' and more' if len(unused) > 6 else ''} under compute, "
                     "but slurm.conf does not name them.")
    if (books := slurm.accounting) and books not in ("localhost", "127.0.0.1"):
        if books not in inv.hosts:
            notes.append(f"slurm.conf names {books[:60]} as the accounting host, which the inventory does not list. The new rules would shut it out.")
        elif not inv.role(books):
            notes.append(f"No rules are checked or written for the accounting host {books}.")
    return {
        "hosts": {r: len(inv.groups[r]) for r in ROLES}, "needs": judged, "doors": sorted(wide, key=lambda d: (not d["anywhere"], -d["strangers"])),
        "notes": notes, "added": added, "files": files, "bridged": bridged,
        "held": {"needs": len(new), "stopped": sum(judge(inv, target, n)["state"] != "open" for n in new),
                 "doors": len(doors(inv, target, new)), "bridge_stopped": sum(judge(inv, over, n)["state"] != "open" for n in (*old, *new))},
        "bridge": [{"to": n.to, "from": n.source} for n in lost], "rollout": roll_out(inv, jobs, lost),
    }
