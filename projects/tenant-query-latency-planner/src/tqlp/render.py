"""Turn a plan into the artefacts an operator would review: a Kubernetes-style pool config and a Terraform variable diff."""

from __future__ import annotations


def manifests(scn: dict, plan: dict) -> str:
    layout = plan["layout"]
    lines = ["# tenant-pools.yaml (illustrative, never applied to a cluster)", "apiVersion: v1", "kind: ConfigMap",
             "metadata:", "  name: query-pool-layout", "data:"]
    if layout["mode"] == "shared":
        lines += ["  mode: shared", f"  workers: \"{layout['workers']}\""]
    else:
        lines += ["  mode: isolated", "  tenants: |"]
        for r in plan["rows"]:
            c = layout["alloc"].get(r["name"], 0)
            cap = plan["cuts"].get(r["name"])
            lines.append(f"    - name: {r['name']}   # {r['tier']}, p99 target {int(r['slo_ms'])} ms")
            lines.append(f"      workers: {c}")
            lines.append(f"      maxQps: {cap if cap is not None else 'unlimited'}")
    return "\n".join(lines)


def terraform(scn: dict, plan: dict) -> str:
    cur, new = scn["workers"], plan["workers"]
    return "\n".join([
        "# terraform plan (excerpt, illustrative)",
        f"~ module.query_pool.min_workers = {cur} -> {new}" if cur != new else f"  module.query_pool.min_workers = {cur} (no change)",
        f"  module.query_pool.max_workers = {scn['budget']} (budget ceiling, unchanged)",
        f"~ module.query_pool.layout = \"{plan['layout']['mode']}\"",
    ])
