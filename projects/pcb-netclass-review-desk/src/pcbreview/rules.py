"""Deterministic design-rule checks. No model output reaches this file."""
from __future__ import annotations

import math
from itertools import combinations

from .board import CLASSES

EPS = 1e-6


def segments(trace: dict) -> list[tuple]:
    return list(zip(trace["points"], trace["points"][1:], strict=False))


def length(board: dict, net: str) -> float:
    return math.fsum(math.dist(a, b) for t in board["traces"] if t["net"] == net for a, b in segments(t))


def _point_segment(p, a, b) -> tuple[float, tuple[float, float]]:
    dx, dy = b[0] - a[0], b[1] - a[1]
    d2 = dx * dx + dy * dy
    u = 0.0 if d2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / d2))
    q = (a[0] + u * dx, a[1] + u * dy)
    return math.dist(p, q), q


def _crosses(a, b, c, d) -> bool:
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def segment_distance(a, b, c, d) -> tuple[float, tuple[float, float]]:
    """Centre-line distance between two segments, and a point where it occurs."""
    if _crosses(a, b, c, d):
        return 0.0, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    options = []
    for p, s, e in ((a, c, d), (b, c, d), (c, a, b), (d, a, b)):
        dist, q = _point_segment(p, s, e)
        options.append((dist, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)))
    return min(options)


def _middle(trace: dict) -> tuple[float, float]:
    a, b = max(segments(trace), key=lambda s: math.dist(*s))
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def _violation(rule: str, nets: list[str], measured: float, required: float, unit: str, at, text: str) -> dict:
    return {"id": f"{rule}:{'+'.join(nets)}", "rule": rule, "nets": nets, "measured": round(measured, 3),
            "required": required, "unit": unit, "at": [round(at[0], 2), round(at[1], 2)], "text": text}


def check(board: dict) -> list[dict]:
    nets = board["nets"]
    cls = {n: CLASSES[v["class"]] for n, v in nets.items() if v.get("class")}
    found: dict[str, dict] = {}

    for t in board["traces"]:
        c = cls.get(t["net"])
        if c and t["width"] < c["width"] - EPS:
            v = _violation("width", [t["net"]], t["width"], c["width"], "mm", _middle(t),
                           f"{t['net']} is {t['width']:.2f} mm wide; {c['label']} needs {c['width']:.2f} mm.")
            found.setdefault(v["id"], v)

    for s, t in combinations(board["traces"], 2):
        if s["net"] == t["net"] or s["layer"] != t["layer"]:
            continue
        # An unclassified net brings no rule of its own, so its spacing is judged by the neighbour's class.
        need = max((cls[n]["clearance"] for n in (s["net"], t["net"]) if n in cls), default=0.0)
        dist, at = min(segment_distance(a, b, c, d) for a, b in segments(s) for c, d in segments(t))
        gap = dist - (s["width"] + t["width"]) / 2
        if gap < need - EPS:
            pair = sorted((s["net"], t["net"]))
            v = _violation("clearance", pair, max(gap, 0.0), need, "mm", at,
                           f"{pair[0]} and {pair[1]} are {max(gap, 0.0):.2f} mm apart; they need {need:.2f} mm.")
            if v["id"] not in found or v["measured"] < found[v["id"]]["measured"]:
                found[v["id"]] = v

    for name, info in nets.items():
        c, mate = cls.get(name), info.get("pair")
        if c and mate and "skew" in c and name < mate:
            a, b = length(board, name), length(board, mate)
            if abs(a - b) > c["skew"] + EPS:
                short = name if a < b else mate
                at = _middle(next(t for t in board["traces"] if t["net"] == short))
                found[f"skew:{name}+{mate}"] = _violation(
                    "skew", [name, mate], abs(a - b), c["skew"], "mm", at,
                    f"{short} is {abs(a - b):.2f} mm shorter than its partner; the pair allows {c['skew']:.2f} mm.")

    for name, c in cls.items():
        vias = [v for v in board["vias"] if v["net"] == name]
        if len(vias) > c["max_vias"]:
            found[f"vias:{name}"] = _violation(
                "vias", [name], len(vias), c["max_vias"], "vias", (vias[0]["x"], vias[0]["y"]),
                f"{name} uses {len(vias)} vias; {c['label']} allows {c['max_vias']}.")

    return sorted(found.values(), key=lambda v: (v["at"][1], v["id"]))
