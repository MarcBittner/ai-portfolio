"""Deterministic fault classifier over fleet telemetry. The model never decides a class."""

from __future__ import annotations

from typing import Any

from .data import MANIFEST
from .xid import parse

TEMP_LIMIT = 85
CRC_LIMIT = 1000
SBE_LIMIT = 100

ACTIONS = {
    "fallen_off_bus": (
        "rma",
        "Drain the node, power-cycle via the BMC, reseat the GPU; open an RMA if the link does not return.",
    ),
    "ecc_failing": (
        "rma",
        "Drain the node and RMA the GPU: uncorrectable errors and no spare rows left.",
    ),
    "nvlink_degraded": (
        "reseat",
        "Drain the node, reseat or replace the NVLink cable/baseboard, rerun nvbandwidth before returning it.",
    ),
    "image_drift": (
        "reimage",
        "Drain the node and reimage to the manifest (driver, kernel, BMC firmware), then rerun the full diagnostic.",
    ),
    "thermal_throttle": (
        "service",
        "Drain the node, replace the failed fan, rerun the stress tests before returning it.",
    ),
}
SEVERITY = {
    "fallen_off_bus": "critical",
    "ecc_failing": "high",
    "nvlink_degraded": "high",
    "thermal_throttle": "high",
    "image_drift": "medium",
}
ORDER = ["fallen_off_bus", "ecc_failing", "nvlink_degraded", "thermal_throttle", "image_drift"]


def _lines(node: dict[str, Any], *needles: str) -> list[str]:
    return [x for x in node["dmesg"] + node["sel"] if any(n in x for n in needles)]


def analyse_node(node: dict[str, Any], manifest: dict[str, str] = MANIFEST) -> dict[str, Any]:
    found: list[dict[str, Any]] = []
    notes: list[str] = []

    def add(cls: str, gpu: int | None, evidence: list[str]) -> None:
        kind, fix = ACTIONS[cls]
        found.append(
            {
                "node": node["id"],
                "gpu": gpu,
                "class": cls,
                "severity": SEVERITY[cls],
                "evidence": evidence,
                "action": kind,
                "fix": fix,
            }
        )

    for g in node["gpus"]:
        i = g["idx"]
        if g["pcie"]["width"] == 0:
            add(
                "fallen_off_bus",
                i,
                [
                    f"GPU{i}: PCIe link width x0 (expected x16)",
                    f"GPU{i}: diag pcie = {g['diag']['pcie']}",
                    *_lines(node, "Xid", "PCIe Fatal")[:3],
                ],
            )
        if g["ecc_dbe"] > 0 or g["remap_failed"] > 0:
            add(
                "ecc_failing",
                i,
                [
                    f"GPU{i}: uncorrectable (DBE) errors {g['ecc_dbe']}, row remap failed {g['remap_failed']}, spare rows {g['remap_avail']}",
                    f"GPU{i}: diag memory = {g['diag']['memory']}",
                    *_lines(node, ": 48,", ": 64,"),
                ],
            )
        bad = {k: v for k, v in g["nvlink_crc"].items() if v >= CRC_LIMIT}
        if bad:
            add(
                "nvlink_degraded",
                i,
                [
                    f"GPU{i}: NVLink CRC errors on links {', '.join(f'{k}={v}' for k, v in bad.items())}",
                    f"GPU{i}: nvbandwidth {g['bandwidth_gbs']} GB/s (healthy peers about 400), diag = {g['diag']['nvbandwidth']}",
                    *_lines(node, ": 74,"),
                ],
            )
        if g["temp_c"] >= TEMP_LIMIT or "hw_thermal_slowdown" in g["throttle"]:
            add(
                "thermal_throttle",
                i,
                [
                    f"GPU{i}: {g['temp_c']} C, throttle reasons {', '.join(g['throttle']) or 'none'}",
                    f"GPU{i}: sm_stress = {g['diag']['sm_stress']}",
                    *_lines(node, "Fan", "Temp"),
                ],
            )
        if 1 < g["ecc_sbe"] < SBE_LIMIT and g["remap_failed"] == 0 and g["ecc_dbe"] == 0:
            notes.append(
                f"GPU{i}: {g['ecc_sbe']} corrected single-bit errors, spare rows {g['remap_avail']}: below the {SBE_LIMIT} limit, no action."
            )
    diffs = [
        f"{k}: node {node['image'][k]}, manifest {v}"
        for k, v in manifest.items()
        if node["image"].get(k) != v
    ]
    if diffs:
        add("image_drift", None, [*diffs, *_lines(node, "API mismatch")])
    events = parse("\n".join(node["dmesg"]))
    if events and not found and all(e["kind"] in ("app", "info") for e in events):
        notes.append(
            f"Xid {sorted({e['xid'] for e in events})}: application-level, no hardware evidence; rerun the diagnostic before acting."
        )
    found.sort(key=lambda f: ORDER.index(f["class"]))
    for f in found:
        f["id"] = f"{node['id']}-{f['class']}-{f['gpu'] if f['gpu'] is not None else 'node'}"
    return {
        "node": node["id"],
        "findings": found,
        "notes": notes,
        "classes": sorted({f["class"] for f in found}) or ["healthy"],
    }


def analyse_fleet(fleet: dict[str, Any]) -> dict[str, Any]:
    nodes = [analyse_node(n, fleet["manifest"]) for n in fleet["nodes"]]
    findings = sorted((f for n in nodes for f in n["findings"]), key=lambda f: ORDER.index(f["class"]))
    return {"fleet": fleet["name"], "nodes": nodes, "findings": findings}
