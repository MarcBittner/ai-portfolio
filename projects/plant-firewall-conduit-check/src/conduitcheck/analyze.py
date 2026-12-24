"""What the firewall really passes between zones, and which of it no conduit allows.

Traffic is a set of boxes (source range, destination range, service range). Subtracting boxes gives
the exact share of traffic each policy decides under first match, so no packet is sampled or missed.
"""

import ipaddress
from itertools import permutations

from .fortios import ALL_SERVICES, PROTO, ChangeError, Config
from .sample import CONDUITS, ZONES

MAX_BOXES = 4000
INTERESTING_PORTS = (502, 44818, 3389, 22, 443)


def subtract(box, cut):
    if any(lo > c_hi or hi < c_lo for (lo, hi), (c_lo, c_hi) in zip(box, cut)):
        return [box]
    pieces, rest = [], list(box)
    for axis, ((lo, hi), (c_lo, c_hi)) in enumerate(zip(box, cut)):
        if lo < c_lo:
            pieces.append((*rest[:axis], (lo, c_lo - 1), *rest[axis + 1 :]))
        if hi > c_hi:
            pieces.append((*rest[:axis], (c_hi + 1, hi), *rest[axis + 1 :]))
        rest[axis] = (max(lo, c_lo), min(hi, c_hi))
    return pieces


def minus(boxes, cuts):
    for cut in cuts:
        boxes = [piece for box in boxes for piece in subtract(box, cut)]
        if len(boxes) > MAX_BOXES:
            raise ChangeError("this change is too intricate for the demo checker")
    return boxes


def merge(ranges):
    merged = []
    for lo, hi in sorted(ranges):
        if merged and lo <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
        else:
            merged.append((lo, hi))
    return merged


def clip(ranges, to):
    return merge((max(a, c), min(b, d)) for a, b in ranges for c, d in to if max(a, c) <= min(b, d))


def policy_boxes(config: Config, policy, source, target):
    _, _, in_if, in_net = ZONES[source]
    _, _, out_if, out_net = ZONES[target]
    if policy.status != "enable" or not {in_if, "any"} & set(policy.srcintf):
        return []
    if not {out_if, "any"} & set(policy.dstintf):
        return []
    sources = clip((r for n in policy.srcaddr for r in config.resolve_address(n)), in_net)
    targets = clip((r for n in policy.dstaddr for r in config.resolve_address(n)), out_net)
    services = merge(r for n in policy.service for r in config.resolve_service(n))
    if len(sources) * len(targets) * len(services) > MAX_BOXES:
        raise ChangeError("this change is too intricate for the demo checker")
    return [(s, d, p) for s in sources for d in targets for p in services]


def decided(config: Config, source, target):
    """For each policy in order: the traffic it is the first to match."""
    taken: list = []
    for policy in config.policies:
        boxes = policy_boxes(config, policy, source, target)
        yield policy, minus(boxes, taken), boxes
        taken += boxes
        if len(taken) > MAX_BOXES:
            raise ChangeError("this change is too intricate for the demo checker")


def never_matching(config: Config, keys):
    """Policies among `keys` that no packet can reach, with the earlier policies that hide them."""
    live, hidden = set(), {key: set() for key in keys}
    for source, target in permutations(ZONES, 2):
        seen = []
        for policy, own, whole in decided(config, source, target):
            if own:
                live.add(policy.id)
            elif policy.id in hidden:
                hidden[policy.id] |= {p.id for p, boxes in seen if any(minus([w], boxes) != [w] for w in whole)}
            seen.append((policy, whole))
    return [
        {"id": p.id, "name": p.name, "hidden_by": sorted(hidden[p.id])}
        for p in config.policies
        if p.id in hidden and p.id not in live and p.status == "enable"
    ]


def service_text(ranges):
    if tuple(ranges) == ALL_SERVICES:
        return "every TCP and UDP port, and ICMP"
    parts = []
    for lo, hi in ranges:
        proto = ("tcp", "udp", "icmp")[lo // 65536]
        low, high = lo % 65536, hi % 65536
        parts.append("icmp" if proto == "icmp" else f"{proto}/{low}" if low == high else f"{proto}/{low}-{high}")
    return ", ".join(parts)


def named_hosts(config: Config):
    return sorted((v[0][0], name) for name, v in config.addresses.items() if v[0][0] == v[0][1])


def example_packet(config: Config, boxes):
    """One concrete packet from the offending traffic, preferring ports and hosts an engineer knows."""
    wanted = [p for p in INTERESTING_PORTS if any(b[2][0] <= p <= b[2][1] for b in boxes)]
    number = wanted[0] if wanted else min(b[2][0] for b in boxes)
    fitting = [b for b in boxes if b[2][0] <= number <= b[2][1]]
    hosts = named_hosts(config)

    def pick(axis):
        known = [a for a, _ in hosts if any(b[axis][0] <= a <= b[axis][1] for b in fitting)]
        return known[0] if known else min(b[axis][0] for b in fitting)

    target = pick(1)
    fitting = [b for b in fitting if b[1][0] <= target <= b[1][1]]
    source = pick(0)
    return {
        "src": str(ipaddress.IPv4Address(source)),
        "dst": str(ipaddress.IPv4Address(target)),
        "proto": ("tcp", "udp", "icmp")[number // 65536],
        "port": number % 65536,
    }


def violations(config: Config):
    found = []
    for source, target in permutations(ZONES, 2):
        allowed = [
            (s, d, p)
            for _, a, b, sources, targets, services, _ in CONDUITS
            if (a, b) == (source, target)
            for s in sources
            for d in targets
            for p in services
        ]
        for policy, own, _ in decided(config, source, target):
            excess = minus(own, allowed) if policy.action == "accept" else []
            if not excess:
                continue
            targets = merge(b[1] for b in excess)
            levels = ZONES[source][1], ZONES[target][1]
            conduit = [f"{c[0]} ({c[6]})" for c in CONDUITS if c[1:3] == (source, target)]
            found.append({
                "policy_id": policy.id,
                "policy_name": policy.name,
                "from_zone": ZONES[source][0],
                "to_zone": ZONES[target][0],
                "pair": [source, target],
                "bypasses_dmz": min(levels) < 3.5 < max(levels),
                "conduit": conduit[0] if conduit else None,
                "example": example_packet(config, excess),
                "services": service_text(merge(b[2] for b in excess)),
                "addresses": sum(hi - lo + 1 for lo, hi in targets),
                "reaches": [n for a, n in named_hosts(config) if any(lo <= a <= hi for lo, hi in targets)],
            })
    return sorted(found, key=lambda v: (not v["bypasses_dmz"], v["pair"][1] != "cell"))


def zone_of(address: int):
    return next((key for key, zone in ZONES.items() if zone[3][0][0] <= address <= zone[3][0][1]), None)


def lookup(config: Config, src: str, dst: str, proto: str, port: int):
    """Policy lookup for one packet, as the firewall would decide it."""
    try:
        a, b = (int(ipaddress.IPv4Address(x)) for x in (src, dst))
    except ValueError:
        raise ChangeError("source and destination must be IPv4 addresses") from None
    source, target = zone_of(a), zone_of(b)
    if source is None or target is None:
        raise ChangeError("that address is in none of the plant's zones")
    if source == target:
        raise ChangeError("both addresses are in one zone, so the packet does not cross this firewall")
    number = PROTO[proto] * 65536 + (0 if proto == "icmp" else port)
    point = ((a, a), (b, b), (number, number))
    for policy in config.policies:
        if any(all(lo <= p[0] <= hi for p, (lo, hi) in zip(point, box))
               for box in policy_boxes(config, policy, source, target)):
            return {"action": policy.action, "policy_id": policy.id, "policy_name": policy.name}
    return {"action": "deny", "policy_id": 0, "policy_name": "implicit deny"}
