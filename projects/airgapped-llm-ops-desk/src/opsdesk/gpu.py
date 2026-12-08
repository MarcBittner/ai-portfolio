"""Synthetic GPU fleet telemetry, diagnosis rules and Prometheus text exposition."""

import copy

SEVERITY = {"critical": 0, "warning": 1}
RUNBOOK_QUERY = {
    "xid79": "Xid 79 GPU fallen off the bus",
    "ecc_uncorrectable": "uncorrectable ECC Xid 48 retired pages",
    "thermal_throttle": "thermal throttling GPU clocks fans",
    "vram_pressure": "CUDA out of memory VRAM context",
    "driver_cuda_mismatch": "CUDA driver version is insufficient",
}


def _gpu(idx: int, temp: int, util: int, used_mb: int, clock: int = 1410, ecc: int = 0,
         xid: tuple[int, ...] = (), throttle: tuple[str, ...] = ()) -> dict:
    return {"gpu": idx, "model": "A10 24GB", "temp_c": temp, "util_pct": util,
            "mem_used_mb": used_mb, "mem_total_mb": 24576, "power_w": 60 + util,
            "sm_clock_mhz": clock,
            "ecc_uncorrected": ecc, "xid": list(xid), "throttle": list(throttle)}


def seed() -> dict:
    return {"as_of": "2026-12-08T09:00:00Z", "nodes": {
        "gpu-n1": {"driver": "550.54", "container_cuda": "12.4", "gpus": [
            _gpu(0, 61, 74, 16200), _gpu(1, 58, 66, 14800)]},
        "gpu-n2": {"driver": "550.54", "container_cuda": "12.4", "gpus": [
            _gpu(0, 91, 98, 22100, clock=705, throttle=("thermal",)), _gpu(1, 64, 70, 15300)]},
        "gpu-n3": {"driver": "550.54", "container_cuda": "12.4", "gpus": [
            _gpu(0, 0, 0, 0, clock=0, xid=(79,)), _gpu(1, 66, 81, 24100)]},
        "gpu-n4": {"driver": "535.104", "container_cuda": "12.4", "gpus": [
            _gpu(0, 40, 0, 300, clock=210)]},
    }}


def inject_ecc(snap: dict) -> dict:
    out = copy.deepcopy(snap)
    g = out["nodes"]["gpu-n1"]["gpus"][1]
    g["ecc_uncorrected"], g["xid"] = 2, [48]
    return out


def _ver(v: str) -> tuple[int, ...]:
    return tuple(int(p) for p in v.split("."))


def _driver_max_cuda(driver: str) -> str:
    return "12.4" if _ver(driver) >= (550,) else "12.2"


def diagnose(snap: dict, node: str | None = None) -> list[dict]:
    found = []
    for name, n in snap["nodes"].items():
        if node and name != node:
            continue
        if _ver(n["container_cuda"]) > _ver(_driver_max_cuda(n["driver"])):
            found.append({"node": name, "gpu": None, "code": "driver_cuda_mismatch",
                          "severity": "critical",
                          "detail": f"driver {n['driver']} supports up to CUDA "
                                    f"{_driver_max_cuda(n['driver'])}, container uses "
                                    f"CUDA {n['container_cuda']}"})
        for g in n["gpus"]:
            base = {"node": name, "gpu": g["gpu"]}
            if 79 in g["xid"]:
                found.append({**base, "code": "xid79", "severity": "critical",
                              "detail": "Xid 79: GPU has fallen off the bus"})
            if g["ecc_uncorrected"] or 48 in g["xid"]:
                found.append({**base, "code": "ecc_uncorrectable", "severity": "critical",
                              "detail": f"{g['ecc_uncorrected']} uncorrectable ECC errors "
                                        "(Xid 48)"})
            if "thermal" in g["throttle"] or g["temp_c"] >= 85:
                found.append({**base, "code": "thermal_throttle", "severity": "warning",
                              "detail": f"{g['temp_c']} C, SM clock {g['sm_clock_mhz']} MHz "
                                        "against 1410 MHz at full speed"})
            if g["mem_used_mb"] / g["mem_total_mb"] >= 0.95:
                pct = round(100 * g["mem_used_mb"] / g["mem_total_mb"])
                found.append({**base, "code": "vram_pressure", "severity": "warning",
                              "detail": f"VRAM {pct} percent used "
                                        f"({g['mem_used_mb']} of {g['mem_total_mb']} MB)"})
    found.sort(key=lambda f: (SEVERITY[f["severity"]], f["node"], f["gpu"] or 0))
    for f in found:
        f["runbook_query"] = RUNBOOK_QUERY[f["code"]]
    return found


def prometheus(snap: dict) -> str:
    rows = [("gpu_temperature_celsius", "temp_c"), ("gpu_utilization_percent", "util_pct"),
            ("gpu_memory_used_mb", "mem_used_mb"), ("gpu_memory_total_mb", "mem_total_mb"),
            ("gpu_power_watts", "power_w"), ("gpu_sm_clock_mhz", "sm_clock_mhz"),
            ("gpu_ecc_uncorrected_total", "ecc_uncorrected")]
    lines = []
    for metric, key in rows:
        lines.append(f"# TYPE {metric} gauge")
        for name, n in snap["nodes"].items():
            for g in n["gpus"]:
                lines.append(f'{metric}{{node="{name}",gpu="{g["gpu"]}"}} {g[key]}')
    lines.append("# TYPE gpu_xid_errors gauge")
    for name, n in snap["nodes"].items():
        for g in n["gpus"]:
            for x in g["xid"]:
                lines.append(f'gpu_xid_errors{{node="{name}",gpu="{g["gpu"]}",xid="{x}"}} 1')
    lines.append("# TYPE gpu_findings gauge")
    for sev in SEVERITY:
        lines.append(f'gpu_findings{{severity="{sev}"}} '
                     f'{sum(f["severity"] == sev for f in diagnose(snap))}')
    return "\n".join(lines) + "\n"
