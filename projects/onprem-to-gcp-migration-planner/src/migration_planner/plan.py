"""Deterministic planner: dispositions, sizing, move groups, waves and cutover gates."""

from __future__ import annotations

import math
from typing import Any

from . import data, notes

TARGETS = {"gke": "GKE", "run_job": "Cloud Run job", "cloudsql": "Cloud SQL", "gce": "Compute Engine",
           "filestore": "Filestore", "onprem": "Stays on premises"}
DB_PORTS = {3306, 5432, 2049}
EOL = {"rhel7": "2024-06", "win2012": "2023-10", "ubuntu18": "2023-05", "ubuntu20": "2025-05"}
USD_VCPU, USD_GB_RAM, USD_GB_DISK = 24.0, 3.2, 0.17
WAVE_SIZE = 5
WEEKS = 12


def disposition(vm: dict[str, Any], flags: set[str]) -> tuple[str, str]:
    if "hardware_tie" in flags or "l2_dependency" in flags:
        return "onprem", "depends on something a VPC cannot provide"
    role, linux = vm["role"], not vm["os"].startswith("win")
    if role in ("mysql", "postgres"):
        if "db_extension" in flags:
            return "gce", "custom database code cannot run on a managed instance"
        return "cloudsql", "managed database with HA and point-in-time recovery"
    if role == "files":
        return "filestore", "managed NFS keeps the mount semantics"
    if role == "batch" and linux:
        return "run_job", "scheduled work with no inbound traffic"
    if role in ("web", "api") and linux:
        return "gke", "stateless Linux service that can be containerised"
    return "gce", "rehost first, modernise after the contract"


def size(vm: dict[str, Any]) -> dict[str, Any]:
    vcpu = max(2, math.ceil(vm["vcpu"] * vm["cpu_p95"] / 100 / 0.6))
    vcpu += vcpu % 2
    ram = max(4, math.ceil(vm["ram_gb"] * vm["ram_p95"] / 100 / 0.75))

    def cost(c: int, r: int) -> int:
        return round(c * USD_VCPU + r * USD_GB_RAM + vm["disk_gb"] * USD_GB_DISK)

    return {"vcpu": vcpu, "ram_gb": ram, "usd_month": cost(vcpu, ram), "usd_like_for_like": cost(vm["vcpu"], vm["ram_gb"])}


def assess(extra: dict[str, list[str]] | None = None) -> list[dict[str, Any]]:
    out = []
    for vm in data.VMS:
        found = notes.rule_flags(vm["note"])
        flags = {f["flag"] for f in found} | set((extra or {}).get(vm["name"], []))
        target, why = disposition(vm, flags)
        row = {**vm, "flags": sorted(flags), "target": target, "target_name": TARGETS[target], "why": why, "size": size(vm)}
        row["eol"] = EOL.get(vm["os"])
        out.append(row)
    return out


def move_groups(rows: list[dict[str, Any]]) -> list[list[str]]:
    """Hosts joined by database or file traffic move together: that traffic does not tolerate the VPN round trip."""
    moving = {r["name"] for r in rows if r["target"] != "onprem"}
    parent = {n: n for n in moving}

    def find(n: str) -> str:
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n

    for s, d, port in data.FLOWS:
        if port in DB_PORTS and s in moving and d in moving:
            parent[find(s)] = find(d)
    groups: dict[str, list[str]] = {}
    for r in rows:
        if r["name"] in moving:
            groups.setdefault(find(r["name"]), []).append(r["name"])
    return list(groups.values())


def waves(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by = {r["name"]: r for r in rows}

    def risk(group: list[str]) -> int:
        score = 0
        for n in group:
            r = by[n]
            score += sum(3 if notes.FLAGS[f]["blocks"] else 1 for f in r["flags"])
            score += 3 if r["role"] in ("mysql", "postgres") else 0
        return score

    packed: list[list[str]] = []
    for g in sorted(move_groups(rows), key=lambda g: (risk(g), len(g), g[0])):
        if packed and len(packed[-1]) + len(g) <= WAVE_SIZE:
            packed[-1].extend(g)
        else:
            packed.append(list(g))
    # weeks 1-3 are discovery and foundation, the last week is hand-over
    span = (WEEKS - 4) / max(1, len(packed))
    out = []
    for i, hosts in enumerate(packed):
        start, end = 4 + round(i * span), 3 + round((i + 1) * span)
        gb = sum(by[n]["disk_gb"] for n in hosts)
        out.append({"id": i + 1, "hosts": hosts, "weeks": [start, max(start, end)], "data_gb": gb,
                    "sync_hours": round(gb * 8000 / (data.LINK_MBPS * 0.7) / 3600, 1),
                    "hybrid": hybrid_flows(i, packed), "risk": risk(hosts)})
    return out


def hybrid_flows(index: int, packed: list[list[str]]) -> list[dict[str, Any]]:
    """Flows that cross the VPN after wave `index` cuts over."""
    cloud = {n for g in packed[: index + 1] for n in g}
    ext = {"internet", "partners"}
    return [{"src": s, "dst": d, "port": p} for s, d, p in data.FLOWS
            if s not in ext and d not in ext and (s in cloud) != (d in cloud)]


def blockers(wave: dict[str, Any], rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    by = {r["name"]: r for r in rows}
    return [{"id": f"{n}:{f}", "host": n, "flag": f, "title": notes.FLAGS[f]["title"], "fix": notes.FLAGS[f]["fix"]}
            for n in wave["hosts"] for f in by[n]["flags"] if notes.FLAGS[f]["blocks"]]


def gate(wave_id: int, resolved: list[str], done: list[int], restore_tested: bool,
         extra: dict[str, list[str]] | None = None) -> dict[str, Any]:
    rows = assess(extra)
    ws = waves(rows)
    wave = next((w for w in ws if w["id"] == wave_id), None)
    if wave is None:
        raise KeyError(wave_id)
    by = {r["name"]: r for r in rows}
    open_ = [b for b in blockers(wave, rows) if b["id"] not in resolved]
    has_db = any(by[n]["role"] in ("mysql", "postgres", "files") for n in wave["hosts"])
    earlier = [w["id"] for w in ws if w["id"] < wave_id and w["id"] not in done]
    checks = [
        {"name": "Blockers resolved", "ok": not open_,
         "detail": "; ".join(f"{b['host']}: {b['title'].lower()}" for b in open_) or "none open"},
        {"name": "Earlier waves cut over", "ok": not earlier,
         "detail": f"waiting on wave {earlier[0]}" if earlier else "in order"},
        {"name": "Restore rehearsal", "ok": restore_tested or not has_db,
         "detail": "passed" if restore_tested else ("not run for this wave's data" if has_db else "no stateful hosts")},
    ]
    return {"wave": wave_id, "ready": all(c["ok"] for c in checks), "checks": checks, "open": open_}


def firewall() -> dict[str, Any]:
    seen = set(data.FLOWS)
    findings = []
    for rid, s, d, p in data.LEGACY_RULES:
        if s == "any" and d == "any":
            findings.append({"id": rid, "verdict": "drop", "why": "any-to-any: replaced by one rule per observed flow"})
        elif (s, d, p) in seen:
            findings.append({"id": rid, "verdict": "keep", "why": f"{s} to {d}:{p} seen in the flow log"})
        else:
            findings.append({"id": rid, "verdict": "drop", "why": f"{s} to {d}:{p}: no traffic in 30 days"})
    covered = {(s, d, p) for _, s, d, p in data.LEGACY_RULES}
    return {"legacy": findings, "needed": len(seen), "only_via_any": len(seen - covered)}


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    cloud = [r for r in rows if r["target"] != "onprem"]
    return {"hosts": len(rows), "moving": len(cloud), "staying": len(rows) - len(cloud),
            "usd_month": sum(r["size"]["usd_month"] for r in cloud),
            "usd_like_for_like": sum(r["size"]["usd_like_for_like"] for r in cloud),
            "eol_hosts": sum(1 for r in rows if r["eol"]), "weeks": WEEKS}
