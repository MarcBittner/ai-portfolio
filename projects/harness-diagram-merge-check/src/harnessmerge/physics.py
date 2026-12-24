"""Steady-state electrical and thermal solve of a DC harness.

Loads draw constant power, so current rises as voltage falls, and wire resistance rises with the
heat that current makes. Both are solved together: Newton's method for the node voltages, inside a
loop that updates each wire's temperature until it stops moving.
"""
import math
from collections import deque

import numpy as np

AMBIENT = 40.0
INSULATION = 105.0
FUSE_LOADING = 0.8
MELT = 400.0
ALPHA = 0.00393
COOLING = 12.0  # W/m2K, still air, convection and radiation together
COPPER_DENSITY = 8.96  # g per mm2 per m

AREA = {22: 0.326, 20: 0.518, 18: 0.823, 16: 1.31, 14: 2.08, 12: 3.31, 10: 5.26, 8: 8.37}


def _wire(area):
    outer_m = (2 * math.sqrt(area / math.pi) + 0.8) / 1000
    return {"area": area, "ohm_per_m": 0.01724 / area, "cooling_per_m": COOLING * math.pi * outer_m}


AWG = {gauge: _wire(area) for gauge, area in AREA.items()}


def grouping(count: int) -> float:
    """Current a wire keeps when it shares a bundle with others."""
    return 1.0 if count <= 1 else 0.85 if count <= 4 else 0.7


def ampacity(awg: int, bundled: int) -> float:
    w = AWG[awg]
    hot = w["ohm_per_m"] * (1 + ALPHA * (INSULATION - 20))
    return math.sqrt(w["cooling_per_m"] * (INSULATION - AMBIENT) / hot) * grouping(bundled)


def temperature(awg: int, bundled: int, amps: float) -> float:
    w = AWG[awg]
    c = amps * amps * w["ohm_per_m"] / (w["cooling_per_m"] * grouping(bundled) ** 2)
    if c * ALPHA >= 0.95:
        return MELT
    return min(MELT, (AMBIENT + c * (1 - 20 * ALPHA)) / (1 - c * ALPHA))


def grams(wire: dict) -> float:
    return AREA[wire["awg"]] * wire["length"] * 2 * COPPER_DENSITY


def bundle_sizes(doc: dict) -> dict[str, int]:
    names = [w["bundle"] for w in doc["wires"].values()]
    return {k: names.count(w["bundle"]) if w["bundle"] else 1 for k, w in doc["wires"].items()}


def depths(doc: dict) -> dict[str, int]:
    """Wires between the battery and each node that has a path to it."""
    near: dict[str, list[str]] = {}
    for w in doc["wires"].values():
        near.setdefault(w["a"], []).append(w["b"])
        near.setdefault(w["b"], []).append(w["a"])
    start = next(k for k, n in doc["nodes"].items() if n["kind"] == "battery")
    seen, todo = {start: 0}, deque([start])
    while todo:
        k = todo.popleft()
        for other in near.get(k, []):
            if other not in seen:
                seen[other] = seen[k] + 1
                todo.append(other)
    return seen


def _voltages(doc, live, temps):
    """Node voltages at the given wire temperatures, or None when no steady state exists."""
    index = {k: i for i, k in enumerate(live)}
    battery = next(n for n in doc["nodes"].values() if n["kind"] == "battery")
    g = np.zeros((len(live), len(live)))
    feed = np.zeros(len(live))
    g[index[battery["id"]], index[battery["id"]]] = 1 / battery["ohms"]
    feed[index[battery["id"]]] = battery["emf"] / battery["ohms"]
    for k, w in doc["wires"].items():
        if w["a"] not in index:
            continue
        i, j = index[w["a"]], index[w["b"]]
        s = 1 / (AWG[w["awg"]]["ohm_per_m"] * (1 + ALPHA * (temps[k] - 20)) * 2 * w["length"])
        g[i, i] += s
        g[j, j] += s
        g[i, j] -= s
        g[j, i] -= s
    power = np.array([doc["nodes"][k].get("power", 0) for k in live], dtype=float)
    v = np.full(len(live), battery["emf"], dtype=float)
    for _ in range(40):
        try:
            step = np.linalg.solve(g - np.diag(power / v**2), g @ v + power / v - feed)
        except np.linalg.LinAlgError:
            return None
        v = v - step
        if not np.all(np.isfinite(v)) or np.any(v <= 0):
            return None
        if np.max(np.abs(step)) < 1e-9:
            return dict(zip(live, v.tolist(), strict=True))
    return None


def _operating_point(doc, live, bundled):
    temps = dict.fromkeys(doc["wires"], AMBIENT)
    for _ in range(60):
        volts = _voltages(doc, live, temps)
        if volts is None:
            return None
        amps = {}
        for k, w in doc["wires"].items():
            r = AWG[w["awg"]]["ohm_per_m"] * (1 + ALPHA * (temps[k] - 20)) * 2 * w["length"]
            amps[k] = (volts[w["a"]] - volts[w["b"]]) / r if w["a"] in volts else 0.0
        fresh = {k: temperature(w["awg"], bundled[k], amps[k]) for k, w in doc["wires"].items()}
        moved = max((abs(fresh[k] - temps[k]) for k in fresh), default=0)
        temps = fresh
        if moved < 1e-3:
            return volts, amps, temps
    return None


def _protection(doc, depth, volts):
    """The most fault current the fuses upstream of each wire would let through."""
    into: dict[str, float] = {}
    out = {}
    order = sorted(depth, key=lambda k: (depth[k], -volts.get(k, 0)))
    rank = {k: i for i, k in enumerate(order)}
    for node in order:
        for k, w in doc["wires"].items():
            if node not in (w["a"], w["b"]):
                continue
            far = w["b"] if w["a"] == node else w["a"]
            if rank[far] < rank[node]:
                continue
            out[k] = min(into.get(node, math.inf), w["fuse"] or math.inf)
            into[far] = into.get(far, 0) + out[k]
    return out


def solve(doc: dict) -> dict:
    depth, bundled = depths(doc), bundle_sizes(doc)
    live = list(depth)
    findings = []

    def find(rule, item, value, limit, text):
        findings.append({"key": f"{rule}:{item['id']}", "rule": rule, "target": item["id"], "label": item["label"],
                         "value": value, "limit": limit, "text": text})

    for k, n in doc["nodes"].items():
        if n["kind"] == "load" and k not in depth:
            find("no_supply", n, None, None, f"{n['label']} has no path to the battery")

    point = _operating_point(doc, live, bundled)
    volts, amps, temps = point or ({}, {}, {})
    if point is None:
        named = False
        for k in live:
            n = doc["nodes"][k]
            if n["kind"] != "load":
                continue
            without = {**doc, "nodes": {**doc["nodes"], k: {**n, "power": 0}}}
            if _operating_point(without, live, bundled):
                named = True
                find("no_operating_point", n, None, None,
                     f"{n['label']} asks for {n['power']:g} W, more than its wiring can carry at any voltage")
        if not named:
            battery = next(n for n in doc["nodes"].values() if n["kind"] == "battery")
            find("no_operating_point", battery, None, None, "The loads together ask for more than the wiring can carry")

    for k in volts:
        n = doc["nodes"][k]
        if n["kind"] == "load" and volts[k] < n["min_v"]:
            find("low_voltage", n, round(volts[k], 2), n["min_v"],
                 f"{n['label']} gets {volts[k]:.2f} V and needs {n['min_v']:g} V")

    protection = _protection(doc, depth, volts)
    wires = {}
    for k, w in doc["wires"].items():
        limit = ampacity(w["awg"], bundled[k])
        current = abs(amps.get(k, 0.0))
        wires[k] = {"amps": amps.get(k, 0.0), "temp": round(temps.get(k, AMBIENT), 1), "ampacity": round(limit, 1),
                    "grams": round(grams(w), 1)}
        if current and temps[k] > INSULATION:
            find("too_hot", w, round(temps[k], 1), INSULATION,
                 f"{w['label']} reaches {'over ' if temps[k] >= MELT else ''}{temps[k]:.0f} °C, "
                 f"insulation is rated {INSULATION:.0f} °C")
        if w["fuse"] and current > FUSE_LOADING * w["fuse"]:
            find("fuse_load", w, round(current, 1), FUSE_LOADING * w["fuse"],
                 f"{w['label']} carries {current:.1f} A, its {w['fuse']:g} A fuse should carry "
                 f"{FUSE_LOADING * w['fuse']:.1f} A at most")
        if k in protection and protection[k] > limit:
            behind = "no fuse" if math.isinf(protection[k]) else f"{protection[k]:g} A of fuse"
            find("fuse_wire", w, None if math.isinf(protection[k]) else protection[k], round(limit, 1),
                 f"{w['label']} has {behind} upstream but is safe only to {limit:.1f} A")
    return {"ok": point is not None, "findings": findings,
            "nodes": {k: {"volts": round(v, 4)} for k, v in volts.items()}, "wires": wires,
            "grams": round(sum(grams(w) for w in doc["wires"].values()), 1)}


def measure(finding: dict, doc: dict, solved: dict) -> float | None:
    """The quantity a finding is about, read from another version of the drawing."""
    key, rule = finding["target"], finding["rule"]
    if rule == "low_voltage":
        return round(solved["nodes"][key]["volts"], 2) if key in solved["nodes"] else None
    if key not in solved["wires"] or not solved["ok"]:
        return None
    wire = solved["wires"][key]
    if rule == "too_hot":
        return wire["temp"]
    if rule == "fuse_load":
        return round(abs(wire["amps"]), 1)
    return None
