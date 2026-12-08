"""Labelled incidents: does the pick match the true cause? Add --live to score the model."""

import argparse
import json
from datetime import date
from pathlib import Path

from . import triage

REPORT = Path(__file__).parent / "eval_report.json"

# (kind, drift paths, log lines, true cause)
CASES = [
    ("direct", ["resources.limits.memory", "tags.owner"],
     ["pod restarted: OOMKilled (exit 137)"], "D1"),
    ("direct", ["tags.owner", "backup_retention_days"],
     ["restore request failed: no snapshot older than 7 days"], "D2"),
    ("direct", ["spec.replicas", "labels.team"],
     ["queue depth 900, no healthy upstream"], "D1"),
    ("direct", ["tags.env", "public_network_access_enabled"],
     ["login attempts from external address 198.51.100.7"], "D2"),
    ("distractor", ["public_network_access_enabled", "resources.limits.memory"],
     ["pod restarted: OOMKilled (exit 137)", "request from external address answered 200"], "D2"),
    ("distractor", ["spec.replicas", "container.image"],
     ["column tenant_id does not exist", "queue depth 40"], "D2"),
    ("paraphrase", ["container.resources.limits.memory", "spec.replicas"],
     ["the kernel killed the process for using more RAM than it was allowed"], "D1"),
    ("paraphrase", ["tags.owner", "readiness_probe.http_get.path"],
     ["load balancer reports every backend failing its health check with 404"], "D2"),
    ("paraphrase", ["max_node_count", "tags.cost_center"],
     ["new pods stay Pending: the autoscaler cannot add another machine"], "D1"),
    ("paraphrase", ["ssl_enforcement_enabled", "disk_size_gb"],
     ["audit scan: database accepted a connection with no transport encryption"], "D1"),
    ("paraphrase", ["resources.limits.memory", "disk_size_gb"],
     ["writes fail: the volume has zero bytes free"], "D2"),
    ("paraphrase", ["container.image", "firewall.source_ranges"],
     ["port scanner on the internet reached the admin port"], "D2"),
]


def finding(i, path):
    return {"id": f"D{i}", "address": "module.app.resource.api", "path": path,
            "live": "changed", "code": "original"}


def run(live=False):
    rows = []
    for kind, paths, logs, truth in CASES:
        found = [finding(i, p) for i, p in enumerate(paths, 1)]
        row = {"kind": kind, "rules": triage.keyword_pick(found, logs) == truth}
        if live:
            result = triage.triage(found, logs, visitor=f"eval-{len(rows)}", retries=12)
            row["model"] = result["cause"] == truth if result["source"] == "model" else None
            row["tier"] = result["label"]
        rows.append(row)
    return rows


def summarise(rows):
    out = {}
    for row in rows:
        s = out.setdefault(row["kind"], {"cases": 0, "rules": 0, "model": 0, "unanswered": 0})
        s["cases"] += 1
        s["rules"] += row["rules"]
        s["model"] += bool(row.get("model"))
        s["unanswered"] += row.get("model") is None
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="also score the model and save")
    args = parser.parse_args()
    rows = run(args.live)
    report = {"date": date.today().isoformat(), "classes": summarise(rows),
              "tiers": sorted({r["tier"] for r in rows if "tier" in r})}
    print(json.dumps(report, indent=1))
    if args.live:
        REPORT.write_text(json.dumps(report, indent=1) + "\n")


if __name__ == "__main__":
    main()
