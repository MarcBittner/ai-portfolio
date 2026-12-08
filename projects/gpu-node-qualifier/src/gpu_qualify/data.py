"""Synthetic bare-metal GPU fleet shaped like DCGM / dmesg / Redfish output. Fictional."""

from __future__ import annotations

import copy
import random
from typing import Any

GPUS_PER_NODE = 8
MANIFEST = {
    "os": "ubuntu-22.04",
    "kernel": "5.15.0-117",
    "driver": "550.90.07",
    "cuda": "12.4",
    "vbios": "96.00.9F.00.01",
    "bmc_fw": "2.14.3",
}
DIAG_TESTS = ["memory", "pcie", "sm_stress", "targeted_stress", "nvbandwidth"]
NVLINKS = 18

CLASSES = ["fallen_off_bus", "ecc_failing", "nvlink_degraded", "image_drift", "thermal_throttle"]

SEEDED = {
    "n03": ("fallen_off_bus", 5),
    "n05": ("ecc_failing", 2),
    "n06": ("nvlink_degraded", 1),
    "n02": ("image_drift", None),
    "n07": ("thermal_throttle", 3),
}
DECOYS = {"n04": ("benign_sbe", 6), "n08": ("app_xid", 0)}


def _gpu(rng: random.Random, idx: int) -> dict[str, Any]:
    return {
        "idx": idx,
        "temp_c": rng.randint(58, 68),
        "throttle": [],
        "ecc_sbe": rng.choice([0, 0, 0, 1]),
        "ecc_dbe": 0,
        "remap_pending": 0,
        "remap_failed": 0,
        "remap_avail": 8,
        "nvlink_crc": {str(i): rng.choice([0, 0, 0, 1]) for i in range(NVLINKS)},
        "pcie": {"gen": 5, "width": 16},
        "diag": dict.fromkeys(DIAG_TESTS, "pass"),
        "bandwidth_gbs": rng.randint(392, 402),
    }


def _node(rng: random.Random, nid: str, rack: str, jobs: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "id": nid,
        "rack": rack,
        "state": "active",
        "jobs": jobs,
        "image": dict(MANIFEST),
        "gpus": [_gpu(rng, i) for i in range(GPUS_PER_NODE)],
        "dmesg": [],
        "sel": [],
    }


def inject(node: dict[str, Any], fault: str, gpu: int | None) -> None:
    g = node["gpus"][gpu] if gpu is not None else None
    if fault == "fallen_off_bus":
        g["pcie"] = {"gen": 5, "width": 0}
        g["diag"]["pcie"] = "fail"
        g["diag"]["memory"] = "skip"
        node["dmesg"] += [
            f"NVRM: Xid (PCI:0000:{0x41 + gpu:02x}:00): 79, GPU has fallen off the bus.",
            f"NVRM: Xid (PCI:0000:{0x41 + gpu:02x}:00): 79, GPU has fallen off the bus.",
            f"pcieport 0000:{0x40 + gpu:02x}:01.0: AER: Uncorrected (Fatal) error received",
        ]
        node["sel"].append(f"PCIe Fatal Error, slot GPU{gpu}, asserted")
    elif fault == "ecc_failing":
        g.update(ecc_dbe=3, ecc_sbe=212, remap_pending=2, remap_failed=1, remap_avail=0)
        g["diag"]["memory"] = "fail"
        node["dmesg"] += [
            f"NVRM: Xid (PCI:0000:{0x41 + gpu:02x}:00): 48, An uncorrectable double bit error (DBE) has occurred",
            f"NVRM: Xid (PCI:0000:{0x41 + gpu:02x}:00): 64, Row remapping failure: no spare rows",
        ]
    elif fault == "nvlink_degraded":
        g["nvlink_crc"]["4"] = 18400
        g["nvlink_crc"]["5"] = 9120
        g["diag"]["nvbandwidth"] = "fail"
        g["bandwidth_gbs"] = 211
        node["dmesg"] += [
            f"NVRM: Xid (PCI:0000:{0x41 + gpu:02x}:00): 74, NVLink: fatal error on link 4 (CRC flit errors)"
        ]
    elif fault == "image_drift":
        node["image"]["driver"] = "550.54.15"
        node["image"]["bmc_fw"] = "2.11.0"
        node["image"]["kernel"] = "5.15.0-91"
        node["dmesg"].append("NVRM: API mismatch: kernel module 550.54.15 vs user-space 550.90.07")
        for gg in node["gpus"][:2]:
            gg["diag"]["sm_stress"] = "fail"
    elif fault == "thermal_throttle":
        g["temp_c"] = 91
        g["throttle"] = ["hw_thermal_slowdown", "sw_thermal_slowdown"]
        g["diag"]["sm_stress"] = "fail"
        g["diag"]["targeted_stress"] = "fail"
        g["bandwidth_gbs"] = 330
        node["sel"] += [
            "Fan 3 (rear-left) Lower Critical going low, RPM 0",
            "GPU3 Temp Upper Critical going high",
        ]
    elif fault == "benign_sbe":
        g["ecc_sbe"] = 4
        node["dmesg"].append(
            f"NVRM: Xid (PCI:0000:{0x41 + gpu:02x}:00): 63, Row remapping event: 1 pending, 8 rows available"
        )
        g["remap_pending"] = 0
    elif fault == "app_xid":
        node["dmesg"] += [
            f"NVRM: Xid (PCI:0000:{0x41 + gpu:02x}:00): 13, Graphics Exception: ESR 0x404600=0x80000002 (pid 48211, python3)",
            f"NVRM: Xid (PCI:0000:{0x41 + gpu:02x}:00): 31, pid=48211, MMU Fault: ENGINE GRAPHICS",
        ]


def build_fleet(
    seed: int = 7, faults: dict[str, tuple[str, int | None]] | None = None, nodes: int = 8
) -> dict[str, Any]:
    rng = random.Random(seed)
    names = ["train-llm-7b", "finetune-vision", "inference-batch", "hpc-cfd"]
    out = []
    for i in range(1, nodes + 1):
        nid = f"n{i:02d}"
        jobs = [{"id": f"{rng.choice(names)}-{rng.randint(100, 999)}", "gpus": GPUS_PER_NODE}]
        out.append(_node(rng, nid, f"r{1 + (i - 1) * 2 // nodes}", jobs))
    for nid, (fault, gpu) in (faults or {}).items():
        inject(next(n for n in out if n["id"] == nid), fault, gpu)
    return {
        "name": "cluster-a",
        "site": "Fictional bare-metal test cluster, 8 nodes x 8 GPUs, 2 racks",
        "manifest": MANIFEST,
        "nodes": out,
    }


def default_fleet() -> dict[str, Any]:
    return build_fleet(7, {**SEEDED, **DECOYS})


def answer_key() -> dict[str, str]:
    key = {n: "healthy" for n in (f"n{i:02d}" for i in range(1, 9))}
    key.update({n: f for n, (f, _) in SEEDED.items()})
    return key


def fresh() -> dict[str, Any]:
    return copy.deepcopy(default_fleet())
