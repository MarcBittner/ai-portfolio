"""Labelled cases written by hand: what a platform engineer expects each cluster to do."""

from __future__ import annotations

from .engine import Cluster, findings, rotate

_WEB = {"replicas": 3, "min_available": 2}

CASES: list[tuple[str, dict, set[str], str]] = [
    ("healthy cluster", {"workloads": {"web": _WEB}}, set(), "clean"),
    ("budget equals replicas", {"workloads": {"web": {"replicas": 3, "min_available": 3}}}, {"pdb-blocks-drain:web"}, "stuck"),
    ("single replica", {"workloads": {"web": {"replicas": 1, "min_available": 0}}}, {"single-replica:web"}, "outage"),
    ("no readiness probe", {"workloads": {"web": {**_WEB, "readiness_probe": False}}}, {"no-readiness-probe:web"}, "errors"),
    ("zonal volume, surge anywhere", {"rotation": {"surge_same_zone": False}, "workloads": {"db": {**_WEB, "zonal_volume": True}}}, {"zone-pinned-volume:db"}, "stuck"),
    ("zonal volume, surge same zone", {"workloads": {"db": {**_WEB, "zonal_volume": True}}}, set(), "clean"),
    ("no surge, room to spare", {"rotation": {"max_surge": 0}, "workloads": {"web": _WEB}}, {"no-surge:rotation"}, "clean"),
    ("one replica with a budget of one", {"workloads": {"web": {"replicas": 1, "min_available": 1}}}, {"single-replica:web"}, "outage"),
]


def outcome(r) -> str:
    if not r.completed:
        return "stuck"
    if r.outage_seconds:
        return "outage"
    return "errors" if r.error_seconds else "clean"


def run() -> dict:
    rows = []
    for name, spec, want_findings, want_outcome in CASES:
        c = Cluster(nodes=3, node_cpu=8, **spec)
        got_findings = {f.id for f in findings(c)}
        got_outcome = outcome(rotate(c))
        rows.append({"case": name, "expected": want_outcome, "got": got_outcome,
                     "findings_expected": sorted(want_findings), "findings_got": sorted(got_findings),
                     "pass": got_findings == want_findings and got_outcome == want_outcome})
    return {"passed": sum(r["pass"] for r in rows), "total": len(rows), "rows": rows}
