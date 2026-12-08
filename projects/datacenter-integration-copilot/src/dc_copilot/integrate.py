"""Generate an integration artefact (device -> point map) and validate it against recorded telemetry."""

from __future__ import annotations

import json
import re
import statistics
from typing import Any

from . import llm
from .catalog import MODELS, SCALES, plausible_range


def _samples_for(c: dict[str, Any], device_id: str) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for s in c["samples"]:
        if s["device"] == device_id:
            out.setdefault(s["point"], []).append(s["raw"])
    return out


def infer_points(device: dict[str, Any], raw: dict[str, list[float]]) -> list[dict[str, Any]]:
    """Offline heuristic: pick the scale that puts the median nearest the middle of the plausible range."""
    pts = []
    for p in device["sample_points"]:
        lo, hi = plausible_range(p["name"])
        vals = raw.get(p["name"], [])
        best, best_d = 1.0, float("inf")
        for sc in SCALES:
            scaled = [v * sc for v in vals]
            if vals and all(lo <= x <= hi for x in scaled):
                d = abs(statistics.median(scaled) - (lo + hi) / 2)
                if d < best_d:
                    best, best_d = sc, d
        pts.append(
            {
                "name": p["name"],
                "address": p["address"],
                "scale": best,
                "unit": p["unit"],
                "lo": lo,
                "hi": hi,
                "origin": "inferred",
            }
        )
    return pts


def _llm_points(device: dict[str, Any], raw: dict[str, list[float]], visitor: str):
    lines = [
        f"{p['name']}: unit {p['unit']}, raw samples {raw.get(p['name'], [])[:4]}"
        for p in device["sample_points"]
    ]
    reply = llm.chat(
        "You map raw industrial register values to engineering units. Answer with one JSON object only: "
        '{"<point name>": {"scale": <number>}} where scale is one of 1000,100,10,1,0.1,0.01,0.001.',
        "Device model CHILLER-Q9, Modbus holding registers.\n" + "\n".join(lines),
        visitor,
    )
    if reply is None:
        return None, None
    m = re.search(r"\{.*\}", reply.text, re.S)
    try:
        data = json.loads(m.group(0)) if m else None
    except ValueError:
        data = None
    return reply, data


def build_artifact(c: dict[str, Any], use_llm: bool = False, visitor: str = "") -> dict[str, Any]:
    devices, notes = [], []
    reply_used = None
    for d in c["devices"]:
        raw = _samples_for(c, d["id"])
        if d["model"] in MODELS:
            m = MODELS[d["model"]]
            pts = [{**p, "origin": "library"} for p in m["points"]]
            proto, transport, port = m["protocol"], m["transport"], m["port"]
        else:
            proto, transport, port = d["protocol"], d["transport"], d["port"]
            pts = infer_points(d, raw)
            if use_llm:
                reply, data = _llm_points(d, raw, visitor)
                accepted = 0
                if isinstance(data, dict):
                    for p in pts:
                        sc = (
                            (data.get(p["name"]) or {}).get("scale")
                            if isinstance(data.get(p["name"]), dict)
                            else None
                        )
                        if sc in SCALES:
                            p["scale"], p["origin"] = float(sc), "model-proposed"
                            accepted += 1
                reply_used = reply
                notes.append(
                    {
                        "device": d["id"],
                        "source": llm.source_label(reply, accepted == 0 and reply is not None),
                        "accepted": accepted,
                    }
                )
        devices.append(
            {
                "id": d["id"],
                "model": d["model"],
                "protocol": proto,
                "transport": transport,
                "host": d["host"],
                "port": port,
                "points": pts,
                **({"community": d["community"]} if "community" in d else {}),
            }
        )
    return {
        "customer": c["id"],
        "poll_interval_s": 30,
        "collector": c["collector"]["ip"],
        "devices": devices,
        "generation": notes,
        "model_tier": reply_used.tier if reply_used else None,
    }


def path_check(c: dict[str, Any], dev: dict[str, Any]) -> tuple[bool, str, str]:
    """Static reachability from config: DNS, VLAN, firewall. Returns (ok, cause, detail)."""
    host = dev["host"]
    cfg = next(d for d in c["devices"] if d["id"] == dev["id"])
    if re.search(r"[a-z]", host):
        dns = c["dns"]
        if dns["resolver_vlan"] != c["collector"]["vlan"] and not any(
            f["src"] == c["collector"]["vlan"]
            and f["dst"] == dns["resolver_vlan"]
            and f["port"] == 53
            for f in c["firewall"]
        ):
            return (
                False,
                "dns_failure",
                f"resolver {dns['resolver']} is not reachable from the collector VLAN",
            )
        if host not in dns["records"]:
            return False, "dns_failure", f"{host} has no record on {dns['resolver']}"
    vlan = cfg["vlan"]
    if vlan == c["collector"]["vlan"]:
        return True, "", "same VLAN"
    for rule in c["firewall"]:
        if (rule["src"], rule["dst"], rule["proto"], rule["port"]) == (
            c["collector"]["vlan"],
            vlan,
            dev["transport"],
            dev["port"],
        ):
            return (
                rule["action"] == "allow",
                "" if rule["action"] == "allow" else "firewall_block",
                rule["id"],
            )
    return (
        False,
        "firewall_block",
        (
            f"no rule allows {dev['transport']}/{dev['port']} from VLAN "
            f"{c['collector']['vlan']} to VLAN {vlan} (default deny)"
        ),
    )


def validate(c: dict[str, Any], art: dict[str, Any]) -> dict[str, Any]:
    results = []
    for dev in art["devices"]:
        raw = _samples_for(c, dev["id"])
        checks = []
        for p in dev["points"]:
            vals = raw.get(p["name"], [])
            if len(vals) < 3:
                checks.append(
                    {
                        "check": "samples",
                        "point": p["name"],
                        "ok": False,
                        "detail": f"{len(vals)} recorded samples, need at least 3",
                    }
                )
                continue
            scaled = [round(v * p["scale"], 3) for v in vals]
            ok = all(p["lo"] <= x <= p["hi"] for x in scaled)
            checks.append(
                {
                    "check": "range",
                    "point": p["name"],
                    "ok": ok,
                    "detail": f"{min(scaled)}..{max(scaled)} {p['unit']} vs allowed {p['lo']}..{p['hi']}",
                }
            )
        ok_path, cause, detail = path_check(c, dev)
        checks.append(
            {
                "check": "path",
                "point": "*",
                "ok": ok_path,
                "cause": cause,
                "detail": detail if not ok_path else f"reachable ({detail})",
            }
        )
        results.append({"device": dev["id"], "ok": all(k["ok"] for k in checks), "checks": checks})
    ready = all(r["ok"] for r in results)
    return {
        "ready": ready,
        "devices": results,
        "failing": [
            {"device": r["device"], **k} for r in results for k in r["checks"] if not k["ok"]
        ],
    }
