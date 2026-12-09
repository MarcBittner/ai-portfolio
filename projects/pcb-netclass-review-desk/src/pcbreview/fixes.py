"""Candidate fixes. A fix is offered only if re-running every check shows its violation gone and nothing new."""
from __future__ import annotations

import copy
import math

from .rules import check, length, segments


def _widen(board: dict, v: dict):
    out = copy.deepcopy(board)
    for t in out["traces"]:
        if t["net"] == v["nets"][0]:
            t["width"] = max(t["width"], v["required"])
    yield out, f"widen {v['nets'][0]} to {v['required']:.2f} mm"


def _nudge(board: dict, v: dict):
    """Slide one straight run sideways. End points stay put because they sit on pads."""
    step = v["required"] - v["measured"] + 0.05
    for net in v["nets"]:
        for ti, t in enumerate(board["traces"]):
            if t["net"] != net:
                continue
            for i in range(1, len(t["points"]) - 2):
                (ax, ay), (bx, by) = t["points"][i], t["points"][i + 1]
                n = math.dist((ax, ay), (bx, by))
                if not n:
                    continue
                nx, ny = -(by - ay) / n, (bx - ax) / n
                for sign in (1, -1):
                    out = copy.deepcopy(board)
                    for p in out["traces"][ti]["points"][i:i + 2]:
                        p[0] = round(p[0] + sign * step * nx, 3)
                        p[1] = round(p[1] + sign * step * ny, 3)
                    yield out, f"move a run of {net} {step:.2f} mm sideways"


def _meander(board: dict, v: dict):
    """Lengthen the shorter side of a pair with a square detour."""
    a, b = v["nets"]
    short = a if length(board, a) < length(board, b) else b
    depth = round(abs(length(board, a) - length(board, b)) / 2, 3)
    for ti, t in enumerate(board["traces"]):
        if t["net"] != short:
            continue
        longest = sorted(range(len(t["points"]) - 1), key=lambda i: -math.dist(*segments(t)[i]))
        for i in longest:
            (ax, ay), (bx, by) = t["points"][i], t["points"][i + 1]
            n = math.dist((ax, ay), (bx, by))
            if n < 4:
                continue
            ux, uy = (bx - ax) / n, (by - ay) / n
            for sign in (1, -1):
                ox, oy = -uy * depth * sign, ux * depth * sign
                s = (ax + ux * (n / 2 - 1), ay + uy * (n / 2 - 1))
                e = (ax + ux * (n / 2 + 1), ay + uy * (n / 2 + 1))
                bump = [list(s), [s[0] + ox, s[1] + oy], [e[0] + ox, e[1] + oy], list(e)]
                out = copy.deepcopy(board)
                out["traces"][ti]["points"][i + 1:i + 1] = [[round(x, 3), round(y, 3)] for x, y in bump]
                yield out, f"add a {depth:.2f} mm deep length-matching detour to {short}"


STRATEGY = {"width": _widen, "clearance": _nudge, "skew": _meander}


def diff(before: dict, after: dict) -> list[dict]:
    changes = []
    for old, new in zip(before["traces"], after["traces"], strict=True):
        if old == new:
            continue
        lines = []
        if old["width"] != new["width"]:
            lines += [f"- width {old['width']:.2f} mm", f"+ width {new['width']:.2f} mm"]
        if old["points"] != new["points"]:
            fmt = "  ".join
            lines += ["- path " + fmt(f"({x:g}, {y:g})" for x, y in old["points"]),
                      "+ path " + fmt(f"({x:g}, {y:g})" for x, y in new["points"])]
        changes.append({"net": old["net"], "layer": old["layer"], "lines": lines, "old": old, "new": new})
    return changes


def propose(board: dict, violation: dict, current: list[dict] | None = None) -> dict:
    before = {v["id"] for v in (current if current is not None else check(board))}
    strategy = STRATEGY.get(violation["rule"])
    if not strategy:
        return {"ok": False, "reason": "No automatic fix: removing vias means rerouting, which is an engineer's call."}
    blocked = None
    for candidate, summary in strategy(board, violation):
        after = {v["id"] for v in check(candidate)}
        new = sorted(after - before)
        if violation["id"] not in after and not new:
            return {"ok": True, "summary": summary, "diff": diff(board, candidate), "board": candidate,
                    "cleared": sorted(before - after)}
        if new and blocked is None:
            blocked = f"Tried to {summary}, but that creates: {', '.join(n.replace(':', ' on ') for n in new)}."
    return {"ok": False, "reason": blocked or "No candidate change clears this without moving a pad."}
