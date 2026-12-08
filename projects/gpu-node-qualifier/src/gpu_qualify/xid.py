"""NVIDIA Xid parser for dmesg lines. Table is a small subset of the public Xid catalog."""

from __future__ import annotations

import re

XID = {
    13: (
        "Graphics engine exception",
        "app",
        "Usually the application (bad kernel launch or memory access). Rerun the diagnostic before blaming hardware.",
    ),
    31: (
        "GPU memory page fault",
        "app",
        "Usually the application. Hardware only if it repeats on a clean diagnostic run.",
    ),
    43: ("GPU stopped processing", "app", "Application hang; reset the GPU and rerun."),
    48: (
        "Double-bit ECC error",
        "hardware",
        "Uncorrectable memory error. Drain the node, check row remapping, RMA the GPU if remap fails.",
    ),
    63: (
        "Row remapping event",
        "info",
        "A bad row was queued for remap. Benign while spare rows remain; reset the GPU to apply it.",
    ),
    64: (
        "Row remapping failure",
        "hardware",
        "No spare rows left. The GPU memory is degrading: RMA.",
    ),
    74: (
        "NVLink error",
        "hardware",
        "NVLink CRC or fatal error. Reseat or replace the NVLink cable/baseboard, then rerun nvbandwidth.",
    ),
    79: (
        "GPU fell off the bus",
        "hardware",
        "PCIe link lost. Drain, power-cycle through the BMC, reseat; RMA if it returns.",
    ),
    119: (
        "GSP RPC timeout",
        "hardware",
        "GPU firmware stopped responding; reset, then check driver/firmware versions.",
    ),
}
_RE = re.compile(r"NVRM: Xid \(PCI:([0-9a-fA-F:.]+)\): (\d+)")


def parse(text: str) -> list[dict]:
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        m = _RE.search(line)
        if not m:
            continue
        code = int(m.group(2))
        name, kind, fix = XID.get(
            code,
            ("Unlisted Xid", "unknown", "Not in this table; look it up in the vendor catalog."),
        )
        out.append(
            {
                "n": n,
                "line": line.strip(),
                "pci": m.group(1),
                "xid": code,
                "name": name,
                "kind": kind,
                "fix": fix,
            }
        )
    return out


def verdict(events: list[dict]) -> dict:
    if not events:
        return {"cause": "inconclusive", "why": "No Xid lines found in the pasted text."}
    hw = [e for e in events if e["kind"] == "hardware"]
    if hw:
        top = max(hw, key=lambda e: e["xid"] == 79)
        return {
            "cause": "hardware",
            "why": f"Xid {top['xid']} ({top['name']}). {top['fix']}",
            "evidence": hw,
        }
    if all(e["kind"] in ("app", "info") for e in events):
        top = events[0]
        return {
            "cause": "application_or_benign",
            "why": f"Xid {top['xid']} ({top['name']}). {top['fix']}",
            "evidence": events,
        }
    return {"cause": "inconclusive", "why": "Xid not in the table; no verdict.", "evidence": events}
