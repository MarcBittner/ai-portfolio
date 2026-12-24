"""SD-WAN model: which services survive when circuits, carriers or edge devices fail."""

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Circuit:
    id: str
    site: str
    carrier: str
    kind: str
    mbps: int
    edge: str
    preference: int


@dataclass(frozen=True)
class Service:
    id: str
    name: str
    priority: int


SERVICES = [
    Service("pay", "Card payments", 1),
    Service("voice", "Phones (VoIP)", 2),
    Service("wms", "Warehouse system", 3),
    Service("video", "Teams and video", 4),
    Service("guest", "Guest Wi-Fi", 5),
]

SITES = {"hq": "Head office", "east": "Fulfillment East", "south": "Fulfillment South", "west": "Fulfillment West"}

# Mbps per service in the busiest hour.
DEMAND = {
    "hq": {"pay": 5, "voice": 40, "wms": 30, "video": 180, "guest": 60},
    "east": {"pay": 3, "voice": 15, "wms": 120, "video": 30, "guest": 20},
    "south": {"pay": 3, "voice": 12, "wms": 110, "video": 25, "guest": 20},
    "west": {"pay": 2, "voice": 8, "wms": 60, "video": 15, "guest": 10},
}

CIRCUITS = [
    Circuit("hq-fib", "hq", "Northline", "fiber", 1000, "hq-edge-1", 1),
    Circuit("hq-cab", "hq", "Metrocable", "cable", 500, "hq-edge-2", 2),
    Circuit("east-fib", "east", "Northline", "fiber", 500, "east-edge-1", 1),
    Circuit("east-lte", "east", "CellOne", "5G backup", 100, "east-edge-2", 2),
    Circuit("south-fib", "south", "Metrocable", "fiber", 500, "south-edge-1", 1),
    Circuit("south-cab", "south", "Metrocable", "cable", 300, "south-edge-2", 2),
    Circuit("west-fib", "west", "Northline", "fiber", 300, "west-edge-1", 1),
    Circuit("west-lte", "west", "CellOne", "5G backup", 50, "west-edge-1", 2),
]

FIXES = {
    "south-carrier": "Move South's second circuit to a different carrier",
    "west-edge": "Add a second edge firewall at West",
    "west-backup": "Raise West's backup from 50 to 150 Mbps",
}


def circuits(fixes: tuple[str, ...] = ()) -> list[Circuit]:
    out = list(CIRCUITS)
    changes = {
        "south-carrier": ("south-cab", {"carrier": "Northline"}),
        "west-edge": ("west-lte", {"edge": "west-edge-2"}),
        "west-backup": ("west-lte", {"mbps": 150}),
    }
    for fix in fixes:
        cid, change = changes[fix]
        out = [replace(c, **change) if c.id == cid else c for c in out]
    return out


def failures(fixes: tuple[str, ...] = ()) -> dict[str, str]:
    cs = circuits(fixes)
    out = {f"carrier:{n}": f"Carrier outage: {n}" for n in sorted({c.carrier for c in cs})}
    out |= {f"edge:{e}": f"Edge firewall down: {e}" for e in sorted({c.edge for c in cs})}
    out |= {f"circuit:{c.id}": f"Circuit cut: {c.id} ({c.kind}, {c.carrier})" for c in cs}
    return out


def is_up(c: Circuit, failed: set[str]) -> bool:
    return not ({f"circuit:{c.id}", f"carrier:{c.carrier}", f"edge:{c.edge}"} & failed)


def simulate(failed: list[str], fixes: tuple[str, ...] = ()) -> dict:
    down = set(failed)
    sites = []
    for site, label in SITES.items():
        own = sorted((c for c in circuits(fixes) if c.site == site), key=lambda c: c.preference)
        up = [c for c in own if is_up(c, down)]
        active = up[0] if up else None
        room = active.mbps if active else 0
        services = []
        for s in SERVICES:
            need = DEMAND[site][s.id]
            got = min(need, room)
            room -= got
            state = "ok" if got == need else "degraded" if got else "down"
            services.append({"id": s.id, "name": s.name, "need": need, "got": got, "state": state})
        sites.append(
            {
                "id": site,
                "name": label,
                "active": active.id if active else None,
                "load": round(100 * sum(x["got"] for x in services) / active.mbps) if active else None,
                "circuits": [
                    {
                        "id": c.id,
                        "carrier": c.carrier,
                        "kind": c.kind,
                        "mbps": c.mbps,
                        "edge": c.edge,
                        "up": is_up(c, down),
                    }
                    for c in own
                ],
                "services": services,
            }
        )
    return {"sites": sites, "steps": troubleshoot(sites, down)}


def troubleshoot(sites: list[dict], down: set[str]) -> list[str]:
    steps = []
    for f in sorted(down):
        kind, name = f.split(":", 1)
        if kind == "carrier":
            steps.append(f"Open a ticket with {name}; quote each circuit ID and the time the tunnels dropped.")
        elif kind == "edge":
            steps.append(f"Check power and console on {name}; confirm its HA peer or the other edge holds the routes.")
        else:
            steps.append(f"On {name}: check interface errors and BGP neighbour state, then call the carrier.")
    for s in sites:
        if s["active"] is None:
            steps.append(f"{s['name']} is offline: move phones to mobile, tell the floor manager, start the on-call bridge.")
        elif any(x["state"] != "ok" for x in s["services"]):
            short = ", ".join(x["name"] for x in s["services"] if x["state"] != "ok")
            steps.append(f"{s['name']} runs on {s['active']} without room for: {short}. Keep QoS order; warn those users.")
    return steps


def risk_scan(fixes: tuple[str, ...] = ()) -> list[dict]:
    """Fail every single thing in turn and keep the ones that cost a service."""
    out = []
    for fid, label in failures(fixes).items():
        hit = []
        offline = []
        for s in simulate([fid], fixes)["sites"]:
            lost = [x["name"] for x in s["services"] if x["state"] != "ok" and x["id"] != "guest"]
            if s["active"] is None:
                offline.append(s["name"])
            elif lost:
                hit.append(f"{s['name']}: {', '.join(lost)}")
        if hit or offline:
            out.append({"failure": fid, "label": label, "offline": offline, "short": hit})
    return sorted(out, key=lambda r: (-len(r["offline"]), -len(r["short"])))
