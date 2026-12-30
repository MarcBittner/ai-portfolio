"""Plays each node drain and router loss on paper and names the lines that leave a service address unreachable."""

import ipaddress

from .model import matches


def pool_of(m: dict, vip: str) -> str | None:
    a = ipaddress.IPv4Address(vip)
    return next((n for n, ranges in m["pools"].items() if any(lo <= a <= hi for lo, hi in ranges)), None)


def accepts(router: dict, node_ip: str, vip: str) -> bool:
    n = router["neighbors"][node_ip]
    if "list" not in n:
        return n.get("map", False) or router["no_policy"]
    host = ipaddress.IPv4Network(vip + "/32")
    for action, net, ge, le in router["lists"].get(n["list"], []):
        low = ge or net.prefixlen
        high = le or (32 if ge else net.prefixlen)
        if host.subnet_of(net) and low <= 32 <= high:
            return action == "permit"
    return False


def pods_of(m: dict, svc: dict, gone: str | None) -> list[dict]:
    return [p for p in m["pods"] if p["node"] != gone and p["node"] in m["nodes"]
            and all(p["labels"].get(k) == v for k, v in svc["selector"].items())]


def session(m: dict, router: dict, node: str) -> dict | None:
    info = m["nodes"][node]
    n = router["neighbors"].get(info["ip"])
    for peer in m["peers"]:
        if (peer["addr"] == router["addr"] and matches(peer["selectors"], info["labels"])
                and n and n.get("as") == peer["my"] and router["asn"] == peer["peer"]):
            return peer
    return None


def paths(m: dict, svc: dict, node_down: str | None, router_down: str | None) -> dict[str, list[str]]:
    pool = pool_of(m, svc["vip"])
    hosting = {p["node"] for p in pods_of(m, svc, node_down)}
    out = {}
    for rname, router in m["routers"].items():
        if rname == router_down:
            continue
        hops = []
        for node, info in m["nodes"].items():
            if node == node_down or not hosting or (svc["policy"] == "Local" and node not in hosting):
                continue
            advertised = any((not ad["pools"] or pool in ad["pools"]) and matches(ad["selectors"], info["labels"])
                             for ad in m["ads"])
            if pool and advertised and session(m, router, node) and accepts(router, info["ip"], svc["vip"]):
                hops.append(node)
        if hops:
            out[rname] = hops[: router["max_paths"]]
    return out


def table(m: dict) -> dict:
    cases = [("normal", None, None)] + [(f"drain {n}", n, None) for n in m["nodes"]]
    cases += [(f"lose {r}", None, r) for r in m["routers"]]
    rows = []
    for svc in m["services"]:
        states, hops = [], []
        record = m["dns"].get(svc["dns"]) if svc["dns"] else None
        named = not svc["dns"] or (record is not None and record[1] == svc["vip"])
        for _, node, router in cases:
            p = paths(m, svc, node, router)
            used = sorted({n for v in p.values() for n in v})
            states.append("up" if used and named else "down")
            hops.append(used)
        rows.append({"name": svc["name"], "vip": svc["vip"], "policy": svc["policy"], "states": states, "nodes": hops})
    return {"scenarios": [c[0] for c in cases], "services": rows}


def down_cells(t: dict) -> int:
    return sum(s.count("down") for s in (r["states"] for r in t["services"]))
