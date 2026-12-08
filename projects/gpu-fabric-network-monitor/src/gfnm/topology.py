"""Reconciliation of the declared cabling and firmware (NetBox-shaped) against what the fabric reports."""
from __future__ import annotations


def _dev(endpoint: str) -> str:
    return endpoint.split(":")[0]


def _entry(kind: str, key: str, text: str, devices: list[str], declared=None, observed=None, expected=False) -> dict:
    return {"id": f"topo:{kind}:{key}", "type": kind, "key": key, "text": text, "devices": devices,
            "declared": declared, "observed": observed, "expected": expected}


def reconcile(decl: dict, obs: dict, now: int) -> list[dict]:
    out: list[dict] = []
    by_pair = {frozenset((x["a"], x["b"])): x for x in obs["links"]}
    by_end: dict[str, list[dict]] = {}
    for x in obs["links"]:
        by_end.setdefault(x["a"], []).append(x)
        by_end.setdefault(x["b"], []).append(x)
    declared_pairs = {frozenset((c["a"], c["b"])) for c in decl["cables"]}
    consumed: set[frozenset] = set()
    for c in decl["cables"]:
        pair = frozenset((c["a"], c["b"]))
        devs = [_dev(c["a"]), _dev(c["b"])]
        hit = by_pair.get(pair)
        if hit:
            consumed.add(pair)
            if hit["speed_g"] != c["speed_g"]:
                out.append(_entry("speed_mismatch", c["id"],
                                  f"{c['id']} is declared {c['speed_g']}G but runs at {hit['speed_g']}G", devs,
                                  c["speed_g"], hit["speed_g"]))
            if hit["oper"] != "up":
                m = c["custom_fields"].get("maintenance")
                covered = bool(m and m["window"][0] <= now <= m["window"][1])
                out.append(_entry(
                    "expected_down" if covered else "link_down", c["id"],
                    f"{c['id']} is down; NetBox maintenance {m['wo']} covers this time" if covered
                    else f"{c['id']} is down and no maintenance is recorded", devs, "up", hit["oper"], covered))
            continue
        moved = [x for end in (c["a"], c["b"]) for x in by_end.get(end, [])
                 if frozenset((x["a"], x["b"])) not in declared_pairs]
        if moved:
            x = moved[0]
            consumed.add(frozenset((x["a"], x["b"])))
            out.append(_entry("moved", c["id"],
                              f"{c['id']} is declared {c['a']} <-> {c['b']} but LLDP sees {x['a']} <-> {x['b']}",
                              sorted({*devs, _dev(x["a"]), _dev(x["b"])}),
                              f"{c['a']} <-> {c['b']}", f"{x['a']} <-> {x['b']}"))
        else:
            out.append(_entry("missing", c["id"], f"{c['id']} is declared but LLDP sees no neighbour", devs,
                              f"{c['a']} <-> {c['b']}", None))
    for pair, x in by_pair.items():
        if pair not in declared_pairs and pair not in consumed:
            out.append(_entry("unexpected", f"{x['a']}~{x['b']}", f"LLDP sees {x['a']} <-> {x['b']}; NetBox has no cable",
                              [_dev(x["a"]), _dev(x["b"])], None, f"{x['a']} <-> {x['b']}"))
    for d, v in sorted(decl["devices"].items()):
        want, got = v.get("firmware_target"), obs["firmware"].get(d)
        if want and got and want != got:
            out.append(_entry("firmware_drift", d, f"{d} runs firmware {got}; NetBox target is {want}", [d], want, got))
    return out


def drift(diff: list[dict]) -> list[dict]:
    return [d for d in diff if not d["expected"]]
