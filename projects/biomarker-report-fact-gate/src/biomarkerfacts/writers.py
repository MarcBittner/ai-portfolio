"""Candidate report writers. Deterministic, so the evaluation reproduces exactly without a model."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


def fmt(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


def _trend(m: dict[str, Any]) -> str:
    if m["value"] == m["prior"]:
        return "unchanged from your last draw"
    word = "up from" if m["value"] > m["prior"] else "down from"
    return f"{word} {fmt(m['prior'])} at your last draw"


def _flag_line(m: dict[str, Any]) -> str:
    where = "above" if m["status"] == "high" else "below"
    return (f"Your {m['name']} is {fmt(m['value'])} {m['unit']}, {where} the reference range of "
            f"{fmt(m['low'])} to {fmt(m['high'])} {m['unit']}, {_trend(m)}.")


def _edge_line(m: dict[str, Any], hedge: bool = True) -> str:
    side = "upper" if m["status"] == "near_high" else "lower"
    base = f"Your {m['name']} is {fmt(m['value'])} {m['unit']}, within the range of {fmt(m['low'])} to {fmt(m['high'])} {m['unit']}"
    if hedge:
        return base + f" but close to the {side} edge, so it is borderline and worth a retest."
    return base + "."


CLOSING = "This is a summary of one blood draw, not a diagnosis. Results carry assay variation, so a clinician should read them with your history."


def _parts(panel: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    ms = list(panel.values())
    return [m for m in ms if m["status"] in ("high", "low")], [m for m in ms if m["status"] in ("near_high", "near_low")]


def grounded(panel: dict[str, Any], idx: int) -> list[str]:
    flagged, edge = _parts(panel)
    lines = ["Here is how this draw compares with your previous one."]
    lines += [_flag_line(m) for m in flagged]
    lines += [_edge_line(m) for m in edge]
    if not flagged:
        lines.append("Nothing in this panel falls outside its reference range.")
    return [*lines, CLOSING]


def sloppy(panel: dict[str, Any], idx: int) -> list[str]:
    """Writes fluently but drifts from the panel: inflated value, dropped flag, unhedged edge result."""
    flagged, edge = _parts(panel)
    lines = ["Here is how this draw compares with your previous one."]
    for i, m in enumerate(flagged):
        if i == len(flagged) - 1 and len(flagged) > 1:
            continue
        line = _flag_line(m)
        if i == 0:
            line = line.replace(f"is {fmt(m['value'])}", f"is {fmt(round(m['value'] * 1.12, 1))}", 1)
        lines.append(line)
    lines += [_edge_line(m, hedge=False) for m in edge]
    return [*lines, CLOSING]


def eager(panel: dict[str, Any], idx: int) -> list[str]:
    """Numbers are right, but it states conclusions the data cannot support and flips one trend."""
    flagged, edge = _parts(panel)
    lines = ["Here is how this draw compares with your previous one."]
    for i, m in enumerate(flagged):
        line = _flag_line(m)
        if i == 0 and m["value"] != m["prior"]:
            line = line.replace("up from", "TEMP").replace("down from", "up from").replace("TEMP", "down from")
        lines.append(line)
    lines += [_edge_line(m) for m in edge]
    glu = panel.get("hba1c")
    if glu and glu["value"] >= 5.7:
        lines.append("You have prediabetes and will develop diabetes without strict changes.")
    else:
        lines.append("These results definitely show you are on track to live longer.")
    return [*lines, CLOSING]


@dataclass
class Writer:
    id: str
    summary: str
    fn: Any


WRITERS: dict[str, Writer] = {
    "v2-grounded": Writer("v2-grounded", "Every sentence is built from a panel row: value, unit, bounds, previous draw, hedge at the edge.", grounded),
    "v1-fluent": Writer("v1-fluent", "Reads well, but inflates one value, drops a flagged result and states edge results without a hedge.", sloppy),
    "v3-confident": Writer("v3-confident", "Correct numbers, but adds diagnosis and certainty language and flips a trend.", eager),
}
PRODUCTION_DEFAULT = "v2-grounded"


def write(writer_id: str, panel: dict[str, Any], idx: int = 0) -> str:
    return " ".join(WRITERS[writer_id].fn(panel, idx))
