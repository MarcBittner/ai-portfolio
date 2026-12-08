"""Admission checks for a GPU host before it joins the cluster: vendor-aware, fix-first, manifests only on pass."""

from __future__ import annotations

import re

import yaml

VENDORS = {
    "nvidia": {"resource": "nvidia.com/gpu", "plugin": "nvidia-device-plugin", "min_driver": (535, 0), "runtime": "nvidia-container-toolkit"},
    "amd": {"resource": "amd.com/gpu", "plugin": "amdgpu-device-plugin", "min_driver": (6, 2), "runtime": "rocm"},
    "gaudi": {"resource": "habana.ai/gaudi", "plugin": "habana-device-plugin", "min_driver": (1, 17), "runtime": "habanalabs"},
}
MIN_DISK_GB, MIN_NIC_GBPS = 500, 25


def parse_report(text: str) -> dict:
    out: dict = {}
    for line in text.splitlines():
        m = re.match(r"\s*([a-z_]+)\s*[:=]\s*(.+?)\s*$", line, re.I)
        if m:
            out[m.group(1).lower()] = m.group(2)
    return out


def _ver(s: str) -> tuple[int, int]:
    m = re.match(r"(\d+)\.(\d+)", s.strip())
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def _num(v: object) -> float:
    m = re.match(r"-?\d+(?:\.\d+)?", str(v))
    return float(m.group(0)) if m else 0.0


def _bool(v: object) -> bool:
    return str(v).strip().lower() in ("yes", "true", "1", "on", "enabled", "synced")


def checks(r: dict) -> list[dict]:
    vendor = str(r.get("vendor", "")).lower()
    spec = VENDORS.get(vendor)
    out: list[dict] = []

    def add(name: str, ok: bool, observed: str, fix: str, blocking: bool = True) -> None:
        out.append({"name": name, "ok": ok, "observed": observed, "fix": "" if ok else fix, "blocking": blocking and not ok})

    add("known_vendor", spec is not None, vendor or "missing", "report vendor as nvidia, amd or gaudi")
    if spec is None:
        return out
    need = spec["min_driver"]
    add("driver_version", _ver(str(r.get("driver", ""))) >= need, str(r.get("driver", "missing")),
        f"install {vendor} driver {need[0]}.{need[1]} or newer from the node image")
    add("container_runtime", _bool(r.get("container_runtime", "no")), str(r.get("container_runtime", "missing")),
        f"install {spec['runtime']} and restart containerd")
    add("gpu_count", _num(r.get("gpu_count", 0)) >= 1, str(r.get("gpu_count", "0")), "no GPU is visible to the driver")
    add("gpu_ecc", _num(r.get("ecc_uncorrected", 0)) == 0, str(r.get("ecc_uncorrected", "0")),
        "uncorrected memory errors: drain, run the vendor diagnostic, RMA the device")
    add("iommu", _bool(r.get("iommu", "no")), str(r.get("iommu", "missing")), "enable IOMMU (BIOS and kernel flag) for device isolation")
    add("cgroup_v2", str(r.get("cgroup", "")).lower() in ("v2", "2", "cgroup2"), str(r.get("cgroup", "missing")),
        "boot with unified cgroup hierarchy (systemd.unified_cgroup_hierarchy=1)")
    add("disk_free", _num(r.get("disk_free_gb", 0)) >= MIN_DISK_GB, f"{r.get('disk_free_gb', 0)} GB",
        f"need {MIN_DISK_GB} GB free for model weights and image cache")
    add("network", _num(r.get("nic_gbps", 0)) >= MIN_NIC_GBPS, f"{r.get('nic_gbps', 0)} Gbps", f"need a {MIN_NIC_GBPS} Gbps link or better")
    add("clock_sync", _bool(r.get("ntp", "no")), str(r.get("ntp", "missing")), "enable chrony; certificate and billing timestamps depend on it", blocking=False)
    return out


def join_manifest(r: dict, pool: str = "customer-hosted") -> str:
    spec = VENDORS[str(r["vendor"]).lower()]
    name = str(r.get("hostname", "node")).lower()
    count = int(_num(r.get("gpu_count", 1)))
    docs = [
        {"apiVersion": "v1", "kind": "Node", "metadata": {"name": name, "labels": {
            "platform/vendor": str(r["vendor"]).lower(), "platform/gpu-model": re.sub(r"[^A-Za-z0-9]+", "-", str(r.get("gpu_model", "unknown"))).strip("-"),
            "platform/gpu-count": str(count), "platform/pool": pool}},
         "spec": {"taints": [{"key": spec["resource"], "value": "present", "effect": "NoSchedule"}]}},
        {"note": f"deploy {spec['plugin']} so {count} x {spec['resource']} becomes allocatable", "resource": spec["resource"]},
    ]
    return yaml.safe_dump_all(docs, sort_keys=False)


def admit(text: str) -> dict:
    r = parse_report(text)
    cs = checks(r)
    blockers = [c for c in cs if c["blocking"]]
    verdict = "admit" if not blockers else "fix_first"
    return {"report": r, "checks": cs, "verdict": verdict, "blockers": [c["name"] for c in blockers],
            "warnings": [c["name"] for c in cs if not c["ok"] and not c["blocking"]],
            "manifest": join_manifest(r) if verdict == "admit" else ""}
