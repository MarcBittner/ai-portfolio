"""Deterministic triage: parse raw logs, localise the fault, attribute it, compute the numbers.

Every number shown to a user comes from here. The model only phrases what this module found.
"""

from __future__ import annotations

import csv
import io
import re
import statistics
from dataclasses import dataclass, field

from .fixtures import GPUS_PER_NODE, Incident, leaf_of

XID_RE = re.compile(r"^\[\s*([\d.]+)\] NVRM: Xid \(PCI:([0-9a-f:]+)\): (\d+),(.*)$")
XID_ECC = {48, 63, 64, 94, 95}
THERMAL_C = 85
BUSBW_ALARM = 0.85

PROVIDER, OURS, CUSTOMER = "provider", "ours", "customer"


@dataclass
class Finding:
    id: str
    cause: str
    attribution: str
    node: str | None
    component: str | None
    confidence: str
    title: str
    evidence: list[str] = field(default_factory=list)
    numbers: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def _rows(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text)))


def busbw(inc: Incident) -> dict:
    expected = inc.job["expected_busbw_gbps"]
    vals = []
    for line in inc.nccl_tests.splitlines():
        if line.startswith("#") or line.startswith("size"):
            continue
        size, bw = line.split(",")
        if int(size) >= 8 << 30:
            vals.append(float(bw))
    measured = statistics.median(vals)
    return {"expected_gbps": expected, "measured_gbps": round(measured, 1),
            "ratio": round(measured / expected, 3), "deficit_pct": round(100 * (1 - measured / expected), 1)}


def _gpu_index(bus: str) -> int:
    return (int(bus.split(":")[1], 16) - 0x18) // 0x10


def _xid_findings(inc: Incident) -> list[Finding]:
    smi = _rows(inc.smi_csv)
    out: list[Finding] = []
    for node, text in inc.dmesg.items():
        by_gpu: dict[int, list[tuple[int, str]]] = {}
        for line in text.splitlines():
            m = XID_RE.match(line)
            if m:
                by_gpu.setdefault(_gpu_index(m.group(2)), []).append((int(m.group(3)), line))
        for g, items in by_gpu.items():
            codes = {c for c, _ in items}
            row = next((r for r in smi if r["node"] == node and int(r["gpu"]) == g), {})
            lines = [ln for _, ln in items]
            if 79 in codes:
                lines += [ln for ln in text.splitlines() if "AER" in ln]
                out.append(Finding(
                    f"F-{node}-gpu{g}", "gpu_fell_off_bus", PROVIDER, node, f"gpu{g}", "high",
                    f"GPU {g} on {node} fell off the PCIe bus (XID 79)", lines,
                    {"xid": 79, "pci_rev": row.get("pci_rev", "?"), "nvidia_smi_readable": row.get("temp_c") != "0"}))
            elif codes & XID_ECC:
                out.append(Finding(
                    f"F-{node}-gpu{g}", "gpu_ecc_failure", PROVIDER, node, f"gpu{g}", "high",
                    f"GPU {g} on {node} has uncorrectable ECC and no spare rows (XID {sorted(codes & XID_ECC)})",
                    lines, {"xids": sorted(codes), "ecc_uncorrectable": int(row.get("ecc_uncorr", 0)),
                            "remap_failures": int(row.get("remap_fail", 0)),
                            "ecc_corrected": int(row.get("ecc_corr", 0))}))
    return out


def _thermal_findings(inc: Incident) -> list[Finding]:
    by_node: dict[str, list[dict]] = {}
    for r in _rows(inc.smi_csv):
        if int(r["temp_c"]) >= THERMAL_C and "THERMAL" in r["throttle"]:
            by_node.setdefault(r["node"], []).append(r)
    out = []
    for node, hot in by_node.items():
        clocks = [int(r["sm_clock_mhz"]) for r in hot]
        drop = round(100 * (1 - min(clocks) / 1980), 1)
        out.append(Finding(
            f"F-{node}-thermal", "thermal_throttle", PROVIDER, node,
            "gpus-" + "-".join(r["gpu"] for r in hot), "high" if len(hot) >= 3 else "medium",
            f"{len(hot)} GPUs on {node} are thermally throttled (up to {max(int(r['temp_c']) for r in hot)} C)",
            [f"{node} gpu{r['gpu']} temp={r['temp_c']}C clock={r['sm_clock_mhz']}MHz throttle={r['throttle']}"
             for r in hot],
            {"hot_gpus": len(hot), "max_temp_c": max(int(r["temp_c"]) for r in hot),
             "min_sm_clock_mhz": min(clocks), "clock_drop_pct": drop,
             "same_node_gpus_in_range": GPUS_PER_NODE - len(hot)}))
    return out


def _ib_findings(inc: Incident) -> list[Finding]:
    out = []
    for r in _rows(inc.ib_csv):
        downed, sym, hours = int(r["link_downed"]), int(r["symbol_errors"]), int(r["window_h"])
        if downed < 3 and sym / hours < 500:
            continue
        node, hca = r["node"], r["hca"]
        ev = [f"{node} {hca} state={r['state']} rate={r['rate_gbps']}Gb/s symbol_errors={sym} link_downed={downed}"]
        ev += [ln for ln in inc.dmesg.get(node, "").splitlines() if hca in ln or "Cable" in ln][:3]
        ev += [ln for ln in inc.nccl_log.splitlines() if "retry counter exceeded" in ln and hca in ln]
        out.append(Finding(
            f"F-{node}-{hca}", "ib_link_flap", PROVIDER, node, hca, "high",
            f"InfiniBand port {hca} on {node} is flapping and degraded to {r['rate_gbps']} Gb/s", ev,
            {"link_downed": downed, "symbol_errors_per_hour": round(sym / hours),
             "rate_gbps": int(r["rate_gbps"]), "expected_rate_gbps": 400}))
    return out


def _transport_finding(inc: Incident) -> list[Finding]:
    socket_nodes = sorted({ln.split(":")[0] for ln in inc.nccl_log.splitlines() if "NET/Socket" in ln})
    if not socket_nodes:
        return []
    env_lines = [ln for ln in inc.job_env.splitlines() if ln.startswith("NCCL_IB_DISABLE")]
    ib = _rows(inc.ib_csv)
    xmit = sum(int(r["xmit_gb"]) for r in ib) / max(len(ib), 1)
    return [Finding(
        "F-job-transport", "nccl_transport_misconfig", CUSTOMER, None, None,
        "high" if env_lines else "medium",
        f"NCCL fell back to TCP sockets on {len(socket_nodes)} nodes; the InfiniBand fabric is idle",
        env_lines + [ln for ln in inc.nccl_log.splitlines() if "NET/Socket" in ln][:2],
        {"nodes_on_sockets": len(socket_nodes), "mean_ib_xmit_gb_24h": round(xmit, 1),
         "ib_disabled_by_env": bool(env_lines)})]


def _placement_finding(inc: Incident, bw: dict) -> list[Finding]:
    leaves: dict[str, list[str]] = {}
    for n in inc.job["nodes"]:
        leaves.setdefault(leaf_of(n), []).append(n)
    if len(leaves) < 2 or bw["ratio"] >= BUSBW_ALARM:
        return []
    split = sorted(len(v) for v in leaves.values())
    return [Finding(
        "F-job-placement", "bad_placement", OURS, None, None, "medium",
        f"The job straddles two leaf switches ({split[1]}+{split[0]} nodes) behind a 3:1 oversubscribed spine",
        [f"{leaf}: {','.join(ns)}" for leaf, ns in sorted(leaves.items())]
        + [ln for ln in inc.topology.splitlines() if "oversubscribed" in ln],
        {"leaf_split": f"{split[1]}+{split[0]}", "leaves_used": len(leaves), "oversubscription": "3:1",
         "busbw_deficit_pct": bw["deficit_pct"]})]


def analyse(inc: Incident) -> dict:
    bw = busbw(inc)
    findings = _xid_findings(inc) + _ib_findings(inc) + _thermal_findings(inc) + _transport_finding(inc)
    if not findings:
        findings = _placement_finding(inc, bw)
    order = {"gpu_fell_off_bus": 0, "gpu_ecc_failure": 1, "ib_link_flap": 2, "thermal_throttle": 3,
             "nccl_transport_misconfig": 4, "bad_placement": 5}
    findings.sort(key=lambda f: order[f.cause])
    if findings:
        verdict = {"fault_found": True, "attribution": findings[0].attribution, "primary": findings[0].id}
    else:
        verdict = {"fault_found": False, "attribution": "none", "primary": None}
    return {"incident": inc.id, "busbw": bw, "findings": [f.as_dict() for f in findings], "verdict": verdict}
