"""Sizing, EVPN-VXLAN sketch, rendered configuration and the validators that gate it.

All numbers are synthetic planning assumptions, listed in ASSUMPTIONS and shown with every design.
"""

from __future__ import annotations

import ipaddress
import math
import re

from . import data, discover

SWITCHES = {
    "ACC-24P": {"ports": 24, "poe_w": 370, "uplinks": 4, "price": 2400},
    "ACC-48P": {"ports": 48, "poe_w": 740, "uplinks": 4, "price": 4200},
    "ACC-48X": {"ports": 48, "poe_w": 1440, "uplinks": 4, "price": 7900},
}
CORE = {"model": "CORE-32C", "price": 18000}
AP = {"model": "AP-7", "price": 650}
OPTIC_PRICE, SUB_PER_DEVICE = 90, 120
POE_W = {"ap": 25.5, "phone": 7.0, "camera": 15.4, "iot": 7.0, "printer": 0.0, "desktop": 0.0}
COVERAGE_SQFT = {"office": 3000, "open": 2000, "warehouse": 9000, "clinic": 2200}
CLIENTS_PER_AP = {"office": 40, "open": 30, "warehouse": 20, "clinic": 30}
NO_SUPPLICANT = ("printer", "camera", "iot", "phone")
SPARE_PORTS, POE_USABLE, POE_WARN = 1.25, 0.90, 0.15
SEGMENTS = {"staff": ("CORP", 10), "voice": ("CORP", 20), "iot": ("IOT", 30), "cameras": ("IOT", 40), "guest": ("GUEST", 50), "mgmt": ("MGMT", 99)}
VRFS = ["CORP", "IOT", "GUEST", "MGMT"]
POOL, RENUMBER_POOL = ipaddress.ip_network("10.200.0.0/16"), ipaddress.ip_network("10.60.0.0/16")

ASSUMPTIONS = [
    "Wireless clients: 2 per staff member plus the handheld count; one AP per coverage area or per client cap, whichever is larger.",
    "Coverage per AP: office 3000, open-plan 2000, clinic 2200, warehouse 9000 square feet. Clients per AP: 40, 30, 30, 20.",
    "PoE draw: AP 25.5 W, camera 15.4 W, phone and IoT 7 W; a switch fleet may load 90% of its PoE budget.",
    "25% spare wired ports on every floor; every access switch has two uplinks, one to each border leaf.",
    "One pair of border leaf switches per site is the EVPN-VXLAN VTEP pair; sites join over eBGP across the WAN.",
    "L2 VNI = 10000 + 1000 x site index + VLAN; L3 VNI = 50000 + VRF index. Existing subnets are kept; new ones come from 10.200.0.0/16.",
    "Prices are invented list prices for illustration. No survey was done: AP counts are a starting point.",
]


def _ceil(x: float) -> int:
    return math.ceil(x - 1e-9)


def wireless(fl: dict) -> dict:
    env = fl["env"]
    clients = fl["staff"] * 2 + fl["wifi_extra"]
    cover, cap = _ceil(fl["sqft"] / COVERAGE_SQFT[env]), _ceil(clients / CLIENTS_PER_AP[env])
    return {"clients": clients, "aps": max(cover, cap, 1), "by": "coverage" if cover >= cap else "capacity"}


def floor_load(fl: dict, aps: int) -> dict:
    w = fl["wired"]
    poe = aps * POE_W["ap"] + sum(w[k] * POE_W[k] for k in POE_W if k != "ap")
    return {"ports_needed": _ceil((sum(w.values()) + aps) * SPARE_PORTS), "poe_w": round(poe, 1)}


def pick_switches(ports_needed: int, poe_w: float) -> tuple[str, int]:
    best = None
    for model, s in SWITCHES.items():
        n = max(_ceil(ports_needed / s["ports"]), _ceil(poe_w / (s["poe_w"] * POE_USABLE)), 1)
        cost = n * s["price"]
        if best is None or (cost, n) < best[0]:
            best = ((cost, n), model, n)
    return best[1], best[2]


def _free_block(pool, prefix: int, used: list) -> ipaddress.IPv4Network:
    for cand in pool.subnets(new_prefix=prefix):
        if not any(cand.overlaps(u) for u in used):
            return cand
    raise ValueError("address pool exhausted")


def _hosts(seg: str, site: dict, aps: int, switches: int) -> int:
    fl = site["floors"]
    wired = lambda k: sum(f["wired"][k] for f in fl)  # noqa: E731
    staff = sum(f["staff"] for f in fl)
    return {"staff": staff * 2 + wired("desktop") + wired("printer"), "voice": wired("phone"), "iot": wired("iot") + sum(f["wifi_extra"] for f in fl),
            "cameras": wired("camera"), "guest": 64, "mgmt": aps + switches + 4}[seg]


def _prefix(hosts: int) -> int:
    return 32 - max(5, math.ceil(math.log2(hosts + 3)))


def build(cid: str, renumber: dict | None = None, inject: str | None = None) -> dict:
    """`renumber` maps "site/segment" to a new subnet (the applied fix); `inject` plants one defect for the eval."""
    c = data.CUSTOMERS[cid]
    flags = discover.flags(c["notes"])
    legacy = [dict(x) for x in c["legacy"]]
    for x in legacy:
        if renumber and f"{x['site']}/{x['segment']}" in renumber:
            x["subnet"] = renumber[f"{x['site']}/{x['segment']}"]
    floors, sites_out, used_global = [], [], [ipaddress.ip_network(x["subnet"]) for x in legacy]
    for si, site in enumerate(c["sites"]):
        site_floors = []
        for fl in site["floors"]:
            wl = wireless(fl)
            if inject == "aps":
                wl["aps"] = max(1, wl["aps"] // 2)
            load = floor_load(fl, wl["aps"])
            model, n = pick_switches(load["ports_needed"], load["poe_w"])
            sw = SWITCHES[model]
            row = {"floor": fl["id"], "name": fl["name"], "site": site["id"], "env": fl["env"], "sqft": fl["sqft"], **wl, **load, "model": model, "switches": n,
                   "ports": n * sw["ports"], "poe_budget_w": n * sw["poe_w"], "uplinks_each": 1 if inject == "uplink" else 2,
                   "classes": [k for k in NO_SUPPLICANT if fl["wired"][k]]}
            if inject == "ports":
                row["ports"] = load["ports_needed"] - 1
            if inject == "poe":
                row["poe_budget_w"] = int(load["poe_w"] * 0.8)
            row["poe_headroom"] = round(1 - load["poe_w"] / row["poe_budget_w"], 3) if row["poe_budget_w"] else -1
            site_floors.append(row)
        floors += site_floors
        aps, nsw = sum(f["aps"] for f in site_floors), sum(f["switches"] for f in site_floors)
        segs = ["staff", "mgmt"] + [s for s, ok in (("voice", any(f["wired"]["phone"] for f in site["floors"])),
                                                    ("iot", any(f["wired"]["iot"] or f["wifi_extra"] for f in site["floors"])),
                                                    ("cameras", any(f["wired"]["camera"] for f in site["floors"])),
                                                    ("guest", "guest" in flags)) if ok]
        vlans = []
        for seg in segs:
            vrf, vid = SEGMENTS[seg]
            old = next((x for x in legacy if x["site"] == site["id"] and x["segment"] == seg), None)
            if old:
                net, vid, kept = ipaddress.ip_network(old["subnet"]), old["vlan"], True
            else:
                net, kept = _free_block(POOL, _prefix(_hosts(seg, site, aps, nsw)), used_global), False
                used_global.append(net)
            vlans.append({"site": site["id"], "segment": seg, "vrf": vrf, "vlan": vid, "vni": 10000 + 1000 * si + vid, "subnet": str(net),
                          "gateway": str(net.network_address + 1), "kept": kept})
        if inject == "vni" and si == 0 and len(vlans) > 1:
            vlans[1]["vni"] = vlans[0]["vni"]
        if inject == "overlap" and si == 0:
            vlans[-1].update(vrf=vlans[0]["vrf"], subnet=vlans[0]["subnet"])
        sites_out.append({"id": site["id"], "name": site["name"], "index": si, "asn": 65100 + si, "aps": aps, "access_switches": nsw, "vlans": vlans,
                          "border_leaf": [f"{site['id']}-bl1", f"{site['id']}-bl2"]})
    radius = list(c["radius"])
    for i in range(len(radius), 2):
        radius.append({"name": f"radius-{i + 1}", "ip": f"10.200.255.{i + 10}", "proposed": True})
    if inject == "radius":
        radius = radius[:1]
    d = {"customer": cid, "flags": sorted(flags), "floors": floors, "sites": sites_out, "radius": radius,
         "dot1x": {"enabled": "dot1x" in flags, "mab_classes": sorted({k for f in floors for k in f["classes"]})},
         "legacy": legacy, "renumbered": sorted(renumber or [])}
    d["config"] = render(d)
    if inject == "render":
        d["config"] = d["config"].replace("vni 10010", "vni 10011", 1)
    d["bom"] = bom(d)
    d["checks"] = validate(d)
    d["status"] = "ready" if all(k["status"] != "fail" for k in d["checks"]) else "blocked"
    d["fixes"] = fixes(d)
    return d


def render(d: dict) -> str:
    vrf_idx = {v: 50000 + i for i, v in enumerate(VRFS)}
    out = []
    for s in d["sites"]:
        out += [f"# {s['border_leaf'][0]}  (pair partner {s['border_leaf'][1]}, same VNIs, router-id .2)", "nv set evpn enable on",
                f"nv set router bgp autonomous-system {s['asn']}", f"nv set router bgp router-id 10.255.{s['index']}.1",
                "nv set vrf default router bgp address-family l2vpn-evpn enable on"]
        for v in s["vlans"]:
            out += [f"nv set bridge domain br_default vlan {v['vlan']} vni {v['vni']}",
                    f"nv set interface vlan{v['vlan']} ip address {v['gateway']}/{v['subnet'].split('/')[1]}",
                    f"nv set interface vlan{v['vlan']} ip vrf {v['vrf']}"]
        for vrf in sorted({v["vrf"] for v in s["vlans"]}):
            out += [f"nv set vrf {vrf} evpn vni {vrf_idx[vrf]}", f"nv set vrf {vrf} router bgp address-family ipv4-unicast route-export to-evpn enable on"]
        out.append("")
    return "\n".join(out)


def bom(d: dict) -> dict:
    lines = []
    aps = sum(f["aps"] for f in d["floors"])
    lines.append({"item": AP["model"], "desc": "Wi-Fi 7 access point", "qty": aps, "unit": AP["price"]})
    for model in SWITCHES:
        q = sum(f["switches"] for f in d["floors"] if f["model"] == model)
        if q:
            s = SWITCHES[model]
            lines.append({"item": model, "desc": f"{s['ports']}-port PoE access switch, {s['poe_w']} W budget", "qty": q, "unit": s["price"]})
    lines.append({"item": CORE["model"], "desc": "EVPN-VXLAN border leaf", "qty": 2 * len(d["sites"]), "unit": CORE["price"]})
    acc = sum(f["switches"] for f in d["floors"])
    lines.append({"item": "SFP+-10G", "desc": "10G uplink optic", "qty": acc * 4, "unit": OPTIC_PRICE})
    for ln in lines:
        ln["total"] = ln["qty"] * ln["unit"]
    devices = aps + acc + 2 * len(d["sites"])
    hardware = sum(ln["total"] for ln in lines)
    return {"lines": lines, "hardware": hardware, "devices": devices, "subscription_year": devices * SUB_PER_DEVICE, "currency": "USD, synthetic"}


def _check(cid, title, status, detail, refs):
    return {"id": cid, "title": title, "status": status, "detail": detail, "refs": refs}


def parse_config(text: str) -> dict:
    l2 = [(int(a), int(b)) for a, b in re.findall(r"vlan (\d+) vni (\d+)", text)]
    l3 = re.findall(r"vrf (\w+) evpn vni (\d+)", text)
    return {"l2": l2, "l3": [(v, int(n)) for v, n in l3]}


def validate(d: dict) -> list[dict]:
    out = []
    short = [f for f in d["floors"] if f["ports"] < f["ports_needed"]]
    out.append(_check("ports", "Wired ports cover demand plus 25% spare", "fail" if short else "pass",
                      "; ".join(f"{f['floor']}: {f['ports']} ports for {f['ports_needed']} needed" for f in short) or "every floor has the ports it needs",
                      [f"floor:{f['floor']}" for f in short]))
    poe_bad = [f for f in d["floors"] if f["poe_w"] > f["poe_budget_w"] * POE_USABLE]
    poe_tight = [f for f in d["floors"] if f not in poe_bad and f["poe_headroom"] < POE_WARN]
    out.append(_check("poe", "PoE draw fits the switch budget", "fail" if poe_bad else "warn" if poe_tight else "pass",
                      "; ".join(f"{f['floor']}: {f['poe_w']} W drawn of {f['poe_budget_w']} W" for f in poe_bad)
                      or "; ".join(f"{f['floor']}: only {round(f['poe_headroom'] * 100)}% PoE headroom" for f in poe_tight) or "all floors keep PoE headroom",
                      [f"floor:{f['floor']}" for f in poe_bad + poe_tight]))
    under = [f for f in d["floors"] if f["aps"] < max(_ceil(f["sqft"] / COVERAGE_SQFT[f["env"]]), _ceil(f["clients"] / CLIENTS_PER_AP[f["env"]]))]
    out.append(_check("aps", "AP count meets coverage and client capacity", "fail" if under else "pass",
                      "; ".join(f"{f['floor']}: {f['aps']} APs, rule needs more" for f in under) or "coverage and capacity both met",
                      [f"floor:{f['floor']}" for f in under]))
    single = [f for f in d["floors"] if f["uplinks_each"] < 2]
    out.append(_check("uplinks", "Every access switch has two uplinks to the border pair", "fail" if single else "pass",
                      "; ".join(f"{f['floor']}: {f['uplinks_each']} uplink" for f in single) or "dual uplinks everywhere", [f"floor:{f['floor']}" for f in single]))
    vlans = [v for s in d["sites"] for v in s["vlans"]]
    parsed = parse_config(d["config"])
    seen: dict[int, list] = {}
    for v in vlans:
        seen.setdefault(v["vni"], []).append(v)
    dup = {n: vs for n, vs in seen.items() if len(vs) > 1}
    plan = sorted((v["vlan"], v["vni"]) for v in vlans)
    drift = sorted(parsed["l2"]) != plan
    out.append(_check("vni", "VNIs are unique and the rendered configuration matches the plan", "fail" if dup or drift else "pass",
                      "; ".join(f"VNI {n} used by {', '.join(v['site'] + '/' + v['segment'] for v in vs)}" for n, vs in dup.items())
                      + ("rendered VLAN-to-VNI lines differ from the plan" if drift else "") or "unique, and the text matches the plan",
                      [f"vni:{n}" for n in dup] + (["config"] if drift else [])))
    clash = []
    for i, a in enumerate(vlans):
        for b in vlans[i + 1:]:
            if a["vrf"] == b["vrf"] and ipaddress.ip_network(a["subnet"]).overlaps(ipaddress.ip_network(b["subnet"])):
                clash.append((a, b))
    out.append(_check("addressing", "No overlapping subnets inside one VRF", "fail" if clash else "pass",
                      "; ".join(f"{a['site']}/{a['segment']} {a['subnet']} overlaps {b['site']}/{b['segment']} {b['subnet']} in VRF {a['vrf']}" for a, b in clash)
                      or "no overlap", [f"subnet:{v['site']}/{v['segment']}" for pair in clash for v in pair]))
    rad_ok = len(d["radius"]) >= 2
    out.append(_check("dot1x", "802.1X has two RADIUS servers and a MAB fallback for devices without a supplicant",
                      "pass" if not d["dot1x"]["enabled"] or rad_ok else "fail",
                      "802.1X not requested" if not d["dot1x"]["enabled"] else
                      (f"{len(d['radius'])} RADIUS servers, MAB for {', '.join(d['dot1x']['mab_classes']) or 'none needed'}" if rad_ok
                       else f"only {len(d['radius'])} RADIUS server: its failure locks out every port"), ["radius"] if not rad_ok else []))
    return out


def fixes(d: dict) -> list[dict]:
    out = []
    for k in d["checks"]:
        if k["status"] != "fail":
            continue
        if k["id"] == "addressing":
            keys = {r.split(":", 1)[1] for r in k["refs"]}
            movable = [x for x in d["legacy"] if not x["locked"] and f"{x['site']}/{x['segment']}" in keys]
            used = [ipaddress.ip_network(v["subnet"]) for s in d["sites"] for v in s["vlans"]]
            moves = {}
            for x in movable:
                new = _free_block(RENUMBER_POOL, ipaddress.ip_network(x["subnet"]).prefixlen, used)
                used.append(new)
                moves[f"{x['site']}/{x['segment']}"] = str(new)
            locked = [f"{x['site']}/{x['segment']}" for x in d["legacy"] if x["locked"] and f"{x['site']}/{x['segment']}" in keys]
            out.append({"check": "addressing", "cause": "Two sites use overlapping subnets in one routed VRF, so the fabric would see duplicate prefixes."
                        + (f" {', '.join(locked)} is locked and cannot move." if locked else ""),
                        "fix": "Renumber the unlocked site: " + ", ".join(f"{k2} to {v2}" for k2, v2 in moves.items()) if moves else "Renumber one of the two subnets.",
                        "apply": {"renumber": moves} if moves else None})
        else:
            text = {"ports": "Add an access switch on the named floors.", "poe": "Use a PoE++ model or add a switch on the named floors.",
                    "aps": "Add APs to the named floors until the rule is met.", "uplinks": "Cable the second uplink to the other border leaf.",
                    "vni": "Re-derive VNIs from site index and VLAN and re-render.", "dot1x": "Add a second RADIUS server (a platform-hosted instance or a second VM)."}[k["id"]]
            out.append({"check": k["id"], "cause": k["detail"], "fix": text, "apply": None})
    return out


def facts(d: dict) -> str:
    b, c = d["bom"], data.CUSTOMERS[d["customer"]]
    return (f"{c['name']}: {len(d['floors'])} floors, {len(d['sites'])} {'site' if len(d['sites']) == 1 else 'sites'}, {sum(f['aps'] for f in d['floors'])} access points, "
            f"{sum(f['switches'] for f in d['floors'])} access switches, {2 * len(d['sites'])} border leaf switches. "
            f"Hardware list total {b['hardware']} dollars; subscription {b['subscription_year']} dollars per year. Design status: {d['status']}.")


def template(d: dict) -> str:
    return (f"Design {d['status']}: " + facts(d).split(": ", 1)[1].replace(" Design status: " + d["status"] + ".", "")
            + (" Every validator passed." if d["status"] == "ready" else " At least one validator failed; the design is not ready to quote."))
