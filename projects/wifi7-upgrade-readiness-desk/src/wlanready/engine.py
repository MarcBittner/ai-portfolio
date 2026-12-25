"""Every count, verdict and config line is computed here. No model is involved."""

from __future__ import annotations

from math import ceil

from . import data


def widths(model: str) -> list[int]:
    return list(data.AP_MODELS[model]["widths"])


def radio(site: dict, model: str, width: int) -> dict:
    ap = data.AP_MODELS[model]
    band = "6 GHz" if ap["six_ghz"] else "5 GHz"
    channels = data.CHANNELS[band][width]
    areas, warnings = [], []
    for a in site["areas"]:
        cover = ceil(a["sqft"] / data.COVERAGE_SQFT[a["walls"]])
        active = ceil(a["devices"] * a["active"])
        demand = active * a["mbps"]
        by_clients = ceil(active / data.ACTIVE_PER_AP)
        by_traffic = ceil(demand / data.AP_MBPS[model][width])
        count = max(cover, by_clients, by_traffic)
        reason = "coverage" if count == cover else "device count" if count == by_clients else "traffic"
        reuse = ceil(count / channels)
        share = a["six_ghz_share"]
        areas.append({"area": a["name"], "closet": a["closet"], "aps": count, "by_coverage": cover, "by_clients": by_clients,
                      "by_traffic": by_traffic, "driver": reason, "active": active, "demand_mbps": demand, "six_ghz_share": share, "reuse": reuse})
        if reuse > 2:
            warnings.append(f"{a['name']}: {count} access points share {channels} channel(s) at {width} MHz, so each channel is used {reuse} times. Use a narrower width.")
        if ap["six_ghz"] and share < 0.5:
            warnings.append(f"{a['name']}: only {round(share * 100)}% of devices can use 6 GHz. The rest stay on 2.4 and 5 GHz and see little of the upgrade.")
    total = sum(x["aps"] for x in areas)
    return {"band": band, "width": width, "channels": channels, "areas": areas, "aps": total, "warnings": warnings}


def switches(site: dict, model: str, plan: dict, upgraded: set[str]) -> list[dict]:
    ap = data.AP_MODELS[model]
    out = []
    for sw in site["switches"]:
        new = sw["name"] in upgraded
        cur = {**sw, **data.UPGRADE_SWITCH, "name": sw["name"]} if new else sw
        aps = sum(a["aps"] for a in plan["areas"] if a["closet"] == sw["closet"])
        free = cur["ports"] - cur["used"]
        full = data.POE_WATTS[cur["poe"]] >= data.POE_WATTS[ap["needs"]]
        each = min(ap["poe_w"], data.POE_WATTS[cur["poe"]])
        need = sw["load_w"] + aps * each
        link = min(cur["port_gbps"], ap["port_gbps"])
        offered = round(sum(a["demand_mbps"] for a in plan["areas"] if a["closet"] == sw["closet"]) / 1000, 1)
        per_ap = round(offered / aps, 2) if aps else 0
        checks = [
            {"check": "Free ports", "ok": aps <= free, "detail": f"{aps} access points, {free} free ports"},
            {"check": "PoE budget", "ok": need <= cur["budget_w"], "detail": f"{need} W needed, {cur['budget_w']} W available"},
            {"check": "PoE class", "ok": full, "detail": f"port gives {cur['poe']}, access point wants {ap['needs']}" + ("" if full else f": runs on {each} W with reduced radios")},
            {"check": "Port speed", "ok": per_ap <= link * 0.7, "detail": f"{cur['port_gbps']:g} Gb/s port, {per_ap:g} Gb/s of planned busy-hour traffic per access point" + (f": peak is capped below the radio's {data.AP_MBPS[model][plan['width']] / 1000:g} Gb/s" if link < data.AP_MBPS[model][plan["width"]] / 1000 else "")},
            {"check": "Uplink", "ok": offered <= cur["uplink_gbps"] * 0.7, "detail": f"{offered:g} Gb/s of planned busy-hour wireless traffic into a {cur['uplink_gbps']:g} Gb/s uplink (70% allowed)"},
        ]
        ok = all(c["ok"] for c in checks)
        out.append({"switch": sw["name"], "closet": sw["closet"], "aps": aps, "replaced": new, "ok": ok, "checks": checks})
    return out


def plan(site_id: str, model: str, width: int, upgraded: set[str]) -> dict:
    site = data.SITES[site_id]
    if width not in widths(model):
        raise ValueError(f"{data.AP_MODELS[model]['name']} is planned at {', '.join(map(str, widths(model)))} MHz")
    rf = radio(site, model, width)
    sw = switches(site, model, rf, upgraded)
    failing = [s["switch"] for s in sw if not s["ok"]]
    return {"site": site_id, "model": model, "radio": rf, "switches": sw, "replace": sorted(upgraded), "failing": failing,
            "ready": not failing, "bom": bom(model, rf, upgraded)}


def bom(model: str, rf: dict, upgraded: set[str]) -> list[dict]:
    rows = [{"item": data.AP_MODELS[model]["name"], "qty": rf["aps"]}, {"item": "Cloud management license, per access point", "qty": rf["aps"]}]
    if upgraded:
        rows += [{"item": data.UPGRADE_SWITCH["name"], "qty": len(upgraded)}, {"item": "Cloud management license, per switch", "qty": len(upgraded)}]
    return rows


def access(site_id: str, model: str) -> dict:
    ap = data.AP_MODELS[model]
    roles = []
    for r in data.SITES[site_id]["roles"]:
        wireless = not r["auth"].startswith("Wired")
        six = ap["six_ghz"] and wireless and (r["auth"].startswith("WPA3") or "OWE" in r["auth"])
        note = ""
        if ap["six_ghz"] and wireless and not six:
            note = "6 GHz requires WPA3 or OWE: these devices stay on 2.4 and 5 GHz on their own network name."
        if r["auth"] == "WPA2-PSK":
            note += " A shared password cannot identify a device: give each its own key and allow only the listed destination."
        roles.append({**r, "six_ghz": six, "note": note.strip()})
    return {"roles": roles, "resources": data.RESOURCES}


def probe(site_id: str, source: str, target: str) -> dict:
    roles = {r["key"]: r for r in data.SITES[site_id]["roles"]}
    r = roles[source]
    if target in roles:
        allowed = False
        rule = f"deny ip vlan {r['vlan']} vlan {roles[target]['vlan']}" if target != source else f"client isolation on vlan {r['vlan']}"
        what = roles[target]["label"]
        if target == source and source not in ("guest", "student", "iot"):
            allowed, rule = True, f"same vlan {r['vlan']}"
    else:
        allowed = target in r["reaches"]
        what = data.RESOURCES[target]
        rule = f"permit vlan {r['vlan']} to {target}" if allowed else f"implicit deny at the end of the vlan {r['vlan']} list"
    return {"source": r["label"], "target": what, "allowed": allowed, "rule": rule}


def config(site_id: str, model: str) -> str:
    roles = access(site_id, model)["roles"]
    lines = [f"! {data.SITES[site_id]['name']}: template in generic switch syntax"]
    for r in roles:
        lines += [f"vlan {r['vlan']}", f" name {r['key']}"]
    for r in roles:
        lines.append(f"ip access-list extended {r['key']}-in")
        lines += [f" permit ip vlan {r['vlan']} object {t}" for t in r["reaches"]]
        lines.append(" deny ip any any")
    lines += [f"class-map match-any {r['key']}\n match dscp {r['dscp']}" for r in roles if r["dscp"]]
    for r in roles:
        if not r["auth"].startswith("Wired"):
            bands = "2.4 5 6" if r["six_ghz"] else "2.4 5"
            lines += [f"wlan {r['key']}", f" security {r['auth']}", f" vlan {r['vlan']}", f" bands {bands}"]
    return "\n".join(lines)


def rollout(site_id: str, model: str, width: int, upgraded: set[str]) -> dict:
    """Zero-touch rollout in two waves: the first closet is the pilot, and its health decides whether the rest is released."""
    p = plan(site_id, model, width, upgraded)
    devices, alerts = [], []
    for wave, sw in enumerate(p["switches"], 1):
        wave = min(wave, 2)
        for n in range(1, sw["aps"] + 1):
            devices.append({"serial": f"AP-{site_id[:3].upper()}-{sw['closet']}-{n:03d}", "switch": sw["switch"], "wave": wave})
        for c in sw["checks"]:
            if not c["ok"]:
                alerts.append({"wave": wave, "switch": sw["switch"], "alert": f"{c['check']}: {c['detail']}"})
    pilot_bad = any(a["wave"] == 1 for a in alerts)
    later_bad = any(a["wave"] == 2 for a in alerts)
    waves = []
    for w in sorted({d["wave"] for d in devices}):
        count = sum(d["wave"] == w for d in devices)
        if w == 1:
            state = "held after claim: pilot unhealthy" if pilot_bad else "configured, firmware current, healthy"
        elif pilot_bad:
            state = "not released: waiting on the pilot"
        else:
            state = "configured with alerts" if later_bad else "configured, firmware current, healthy"
        waves.append({"wave": w, "devices": count, "state": state})
    steps = ["Serial numbers claimed into the site before the boxes ship",
             f"Template applied on first boot: {len(access(site_id, model)['roles'])} VLANs, access lists, QoS and network names",
             "Firmware brought to the approved release, pilot closet first"]
    return {"steps": steps, "waves": waves, "alerts": alerts, "devices": devices[:8], "total": len(devices), "complete": not alerts}


def compare(site_id: str) -> list[dict]:
    """The same site planned with each generation at its middle channel width."""
    rows = []
    for model, ap in data.AP_MODELS.items():
        width = widths(model)[1]
        replace = recommended(site_id, model, width)
        rows.append({"model": model, "name": ap["name"], "width": width, "aps": radio(data.SITES[site_id], model, width)["aps"],
                     "replace": sorted(replace), "ready": plan(site_id, model, width, replace)["ready"]})
    return rows


def recommended(site_id: str, model: str, width: int) -> set[str]:
    """Replace only the switches that fail a check as they stand."""
    return {s["switch"] for s in plan(site_id, model, width, set())["switches"] if not s["ok"]}
