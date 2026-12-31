"""The made-up network and its inventory: which cable carries which connection, which connection carries which customer line."""

import random
from collections import deque
from dataclasses import dataclass
from functools import cache

# name, x, y on a 1000 x 560 drawing
SITES = [
    ("Alder", 60, 90), ("Birch", 190, 60), ("Cedar", 330, 80), ("Dogwood", 470, 50), ("Elm", 610, 80), ("Fir", 750, 55),
    ("Ginkgo", 900, 90), ("Hazel", 90, 220), ("Ironwood", 230, 190), ("Juniper", 370, 220), ("Kapok", 510, 180),
    ("Larch", 650, 220), ("Maple", 790, 190), ("Nutmeg", 930, 240), ("Oak", 60, 360), ("Pine", 200, 330),
    ("Quince", 350, 370), ("Rowan", 500, 320), ("Spruce", 640, 370), ("Teak", 780, 330), ("Upas", 900, 390),
    ("Viburnum", 110, 500), ("Willow", 250, 470), ("Xylosma", 400, 510), ("Yew", 540, 460), ("Zelkova", 680, 510),
    ("Aspen", 820, 470), ("Beech", 945, 510), ("Cypress", 430, 130), ("Ebony", 720, 140),
]
# places where cable is spliced but no router stands: the two cable sections on either side cannot be told apart by alarms
HUTS = [("Hut 1", 290, 290), ("Hut 2", 710, 430)]

CABLES = [
    "Alder Birch", "Birch Cedar", "Cedar Dogwood", "Dogwood Elm", "Elm Fir", "Fir Ginkgo", "Alder Hazel", "Birch Ironwood",
    "Cedar Juniper", "Cedar Cypress", "Cypress Kapok", "Dogwood Kapok", "Elm Larch", "Fir Ebony", "Ebony Maple",
    "Ginkgo Nutmeg", "Hazel Ironwood", "Ironwood Juniper", "Juniper Kapok", "Kapok Larch", "Larch Maple", "Maple Nutmeg",
    "Hazel Oak", "Ironwood Pine", "Juniper Hut 1", "Hut 1 Quince", "Kapok Rowan", "Larch Spruce", "Maple Teak",
    "Nutmeg Upas", "Oak Pine", "Pine Quince", "Quince Rowan", "Rowan Spruce", "Spruce Teak", "Teak Upas", "Oak Viburnum",
    "Pine Willow", "Quince Xylosma", "Rowan Yew", "Spruce Hut 2", "Hut 2 Zelkova", "Teak Aspen", "Upas Beech",
    "Viburnum Willow", "Willow Xylosma", "Xylosma Yew", "Yew Zelkova", "Zelkova Aspen", "Aspen Beech",
]
KINDS = ["Clinic", "School district", "Credit union", "Mobile carrier", "Data center", "Retailer", "City office", "Library system"]


@dataclass(frozen=True)
class Link:
    id: str
    a: str
    b: str
    a_port: str
    b_port: str
    sections: tuple


@dataclass(frozen=True)
class Circuit:
    id: str
    customer: str
    a: str
    z: str
    paths: tuple  # working path first, then the spare path when there is one; each a tuple of link ids


@dataclass(frozen=True)
class Inventory:
    sections: dict  # id -> (end, end)
    links: dict
    circuits: dict

    def without(self, link_id):
        return Inventory(self.sections, {k: v for k, v in self.links.items() if k != link_id}, self.circuits)


def host(site):
    return f"rtr-{site.lower()}.example.net"


def _ends(cable):
    words = cable.split()
    if words[0] == "Hut":
        return f"Hut {words[1]}", words[2]
    if len(words) == 3:
        return words[0], f"Hut {words[2]}"
    return words[0], words[1]


def _route(adj, start, goal, banned=frozenset()):
    """Fewest hops; adj: node -> [(neighbour, edge id, fiber sections of the edge)]."""
    seen, queue = {start}, deque([(start, ())])
    while queue:
        node, path = queue.popleft()
        if node == goal:
            return path
        for nxt, edge, sections in adj.get(node, ()):
            if nxt not in seen and not banned.intersection(sections):
                seen.add(nxt)
                queue.append((nxt, path + (edge,)))
    return None


@cache
def build(seed=7):
    rng = random.Random(seed)
    sections = {f"S{i + 1:02d}": _ends(c) for i, c in enumerate(CABLES)}
    fiber = {}
    for sid, (a, b) in sections.items():
        fiber.setdefault(a, []).append((b, sid, (sid,)))
        fiber.setdefault(b, []).append((a, sid, (sid,)))
    huts = {h[0] for h in HUTS}
    pairs = [(a, b) for a, b in sections.values() if a not in huts and b not in huts]
    pairs += [("Juniper", "Quince"), ("Spruce", "Zelkova")]
    names = [s[0] for s in SITES]
    far = [(a, b) for i, a in enumerate(names) for b in names[i + 1:] if 2 <= len(_route(fiber, a, b)) <= 3]
    pairs += rng.sample(far, 58)
    links, ports = {}, {}
    for i, (a, b) in enumerate(pairs):
        lid = f"L{i + 1:02d}"
        ports[a] = ports.get(a, -1) + 1
        ports[b] = ports.get(b, -1) + 1
        links[lid] = Link(lid, a, b, f"xe-0/0/{ports[a]}", f"xe-0/0/{ports[b]}", _route(fiber, a, b))
    hops = {}
    for link in links.values():
        hops.setdefault(link.a, []).append((link.b, link.id, link.sections))
        hops.setdefault(link.b, []).append((link.a, link.id, link.sections))
    circuits = {}
    for i in range(180):
        a, z = rng.sample(names, 2)
        working = _route(hops, a, z)
        paths = [working]
        if rng.random() < 0.6:
            used = frozenset(s for lid in working for s in links[lid].sections)
            spare = _route(hops, a, z, banned=used)
            if spare:
                paths.append(spare)
        cid = f"CKT-{i + 1:04d}"
        circuits[cid] = Circuit(cid, f"{KINDS[i % len(KINDS)]} {i // len(KINDS) + 1}", a, z, tuple(paths))
    return Inventory(sections, links, circuits)


def cable_name(inv, sid):
    a, b = inv.sections[sid]
    return f"{a} – {b}"


def link_name(link):
    return f"{link.a} – {link.b}"
