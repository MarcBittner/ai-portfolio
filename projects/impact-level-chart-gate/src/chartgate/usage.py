"""Cloud usage profile per impact level: estimate from rendered requests, reconciled with sample usage."""

import math
import re

HOURS = 730
# Invented unit rates in USD. Higher impact levels cost more.
RATES = {"il2": (0.040, 0.0050, 0.10), "il4": (0.052, 0.0065, 0.13), "il5": (0.061, 0.0076, 0.15)}
# Invented p95 use of one replica over the last 30 days: (vCPU, GiB).
USAGE = {
    "il2": {"portal": (0.31, 2.1), "map-server": (1.2, 7.4), "data-store": (0.8, 5.0)},
    "il4": {"portal": (0.72, 3.1), "map-server": (1.6, 11.2), "data-store": (1.5, 6.4)},
    "il5": {"portal": (0.55, 2.8), "map-server": (3.5, 14.1), "data-store": (1.7, 6.9)},
}


def cpu(v) -> float:
    s = str(v)
    return float(s[:-1]) / 1000 if s.endswith("m") else float(s)


def gib(v) -> float:
    m = re.fullmatch(r"([\d.]+)(Gi|Mi)", str(v))
    if not m:
        raise ValueError(f"memory {v} must be in Mi or Gi")
    return float(m[1]) / (1024 if m[2] == "Mi" else 1)


def _cost(level: str, replicas: int, vcpu: float, mem: float, disk: float) -> float:
    c, m, d = RATES[level]
    return replicas * ((vcpu * c + mem * m) * HOURS + disk * d)


def profile(level: str, docs: list[dict]) -> dict:
    rows = []
    for d in docs:
        if d.get("kind") not in ("Deployment", "StatefulSet"):
            continue
        name, spec = d["metadata"]["name"], d["spec"]
        res = spec["template"]["spec"]["containers"][0].get("resources") or {}
        req = res.get("requests") or {}
        n, vcpu, mem = int(spec.get("replicas") or 0), cpu(req.get("cpu", 0)), gib(req.get("memory", "0Gi"))
        claims = spec.get("volumeClaimTemplates") or []
        disk = gib(claims[0]["spec"]["resources"]["requests"]["storage"]) if claims else 0
        used_cpu, used_mem = USAGE[level].get(name, (vcpu, mem))
        rec_cpu = math.ceil(used_cpu * 1.3 * 4) / 4
        rec_mem = math.ceil(used_mem * 1.3)
        estimate = _cost(level, n, vcpu, mem, disk)
        right = _cost(level, n, rec_cpu, rec_mem, disk)
        rows.append({
            "workload": name, "replicas": n, "cpu": vcpu, "memory_gib": mem, "storage_gib": disk,
            "used_cpu": used_cpu, "used_memory_gib": used_mem,
            "cpu_use_pct": round(100 * used_cpu / vcpu) if vcpu else 0,
            "recommended_cpu": rec_cpu, "recommended_memory_gib": rec_mem,
            "monthly_estimate": round(estimate), "monthly_rightsized": round(right),
            "tags": d["metadata"].get("labels") or {},
        })
    return {
        "level": level, "rows": rows,
        "monthly_estimate": sum(r["monthly_estimate"] for r in rows),
        "monthly_rightsized": sum(r["monthly_rightsized"] for r in rows),
        "reserve_vcpu": math.floor(sum(r["replicas"] * min(r["cpu"], r["recommended_cpu"]) for r in rows)),
    }


def rightsizing_values(prof: dict) -> str:
    """A Helm values override that moves requests to p95 use plus 30 percent."""
    lines = ["workloads:"]
    for r in prof["rows"]:
        head, *rest = r["workload"].split("-")
        key = head + "".join(w.title() for w in rest)
        lines += [f"  {key}:", "    resources:",
                  f"      requests: {{cpu: \"{r['recommended_cpu']:g}\", memory: {r['recommended_memory_gib']}Gi}}"]
    return "\n".join(lines) + "\n"


def csv_sheet(prof: dict) -> str:
    cols = ["workload", "replicas", "cpu", "memory_gib", "storage_gib", "monthly_estimate"]
    tag_cols = ["program", "task-order", "owner", "cost-center"]
    out = [",".join(["impact_level", *cols, *tag_cols])]
    for r in prof["rows"]:
        cells = [prof["level"], *(str(r[c]) for c in cols), *(str(r["tags"].get(t, "")) for t in tag_cols)]
        # A leading =, +, - or @ would run as a spreadsheet formula.
        cells = ["'" + c if c[:1] in "=+-@" else c for c in cells]
        out.append(",".join('"' + c.replace('"', '""') + '"' for c in cells))
    return "\n".join(out) + "\n"
