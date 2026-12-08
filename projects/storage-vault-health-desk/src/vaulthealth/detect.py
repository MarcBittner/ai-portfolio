"""Deterministic scoreboard and alerts. Every number the model may quote is computed here."""

from __future__ import annotations

from collections import Counter
from typing import Any

from .fleet import PARITY, PATCH_SLA_DAYS, SLO_BUDGET_MIN, SLOTS, Fleet, Pod

BATCH_MIN_FAILURES = 5
BATCH_RATIO = 3.0


def margin(pods: list[Pod], also_down: frozenset[str] = frozenset()) -> int:
    """Spare shards left in the worst stripe of a vault. 0 = next loss is unreadable."""
    down = {p.id for p in pods if not p.up} | (also_down & {p.id for p in pods})
    lost = Counter(s for p in pods if p.id not in down for s in p.failed)
    return PARITY - len(down) - max(lost.values(), default=0)


def scoreboard(f: Fleet) -> list[dict[str, Any]]:
    rows = []
    for vault, pods in sorted(f.vaults().items()):
        m = margin(pods)
        per_rack = Counter(p.rack for p in pods)
        left = round(SLO_BUDGET_MIN - f.unavailable_min[vault], 1)
        rows.append({
            "vault": vault,
            "margin": m,
            "status": "critical" if m <= 0 else "at-risk" if m == 1 else "ok",
            "pods_down": sum(not p.up for p in pods),
            "failed_drives": sum(len(p.failed) for p in pods),
            "max_shards_per_rack": max(per_rack.values()),
            "unpatched": sum(not p.patched for p in pods),
            "slo_budget_left_min": left,
        })
    return rows


def alerts(f: Fleet) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []

    def add(kind: str, severity: str, subject: str, summary: str, action: str) -> None:
        out.append({"kind": kind, "severity": severity, "subject": subject,
                    "summary": summary, "action": action})

    for rack, n in sorted(Counter(p.rack for p in f.pods.values() if not p.up).items()):
        if n >= 3:
            add("domain_down", "page", rack, f"{n} pods down together in {rack}",
                "Treat as one power or network event; restore the rack before touching single pods.")
    for row in scoreboard(f):
        v = row["vault"]
        if row["margin"] <= 0:
            add("durability_critical", "page", v,
                f"{v} has " + ("unreadable data" if row["margin"] < 0 else "no spare shards")
                + f" ({row['pods_down']} pods down, parity is {PARITY})",
                "Freeze maintenance on this vault, stop writes to it, rebuild first.")
        elif row["margin"] == 1:
            add("durability_at_risk", "page", v, f"{v} has 1 spare shard left",
                "Rebuild the affected stripe first and hold reboots on this vault.")
        if row["max_shards_per_rack"] > PARITY:
            add("placement_violation", "ticket", v,
                f"{v} keeps {row['max_shards_per_rack']} shards in one rack; parity is {PARITY}",
                "Move pods so no rack holds more shards than parity; add the check to vault deploy.")
    total: Counter[str] = Counter()
    failed: Counter[str] = Counter()
    for p in f.pods.values():
        for s in range(SLOTS):
            total[f.batch(p.id, s)] += 1
        for s in p.failed:
            failed[f.batch(p.id, s)] += 1
    for b, n in sorted(failed.items()):
        rest_n = sum(failed.values()) - n
        rest_rate = max(rest_n, 1) / (sum(total.values()) - total[b])
        ratio = (n / total[b]) / rest_rate
        if n >= BATCH_MIN_FAILURES and ratio >= BATCH_RATIO:
            add("correlated_batch", "ticket", b,
                f"Drive batch {b} fails {ratio:.1f}x as often as the rest ({n} failures)",
                "Open a vendor case, stop deploying this batch, pre-stage spares.")
    late = [p for p in f.pods.values() if not p.patched and p.cve_age_days > PATCH_SLA_DAYS]
    if late:
        age = max(p.cve_age_days for p in late)
        add("patch_overdue", "ticket", "kernel-fix",
            f"{len(late)} pods are past the {PATCH_SLA_DAYS}-day patch SLA (oldest {age} days)",
            "Schedule safe reboot waves; record an exception for any vault that must wait.")
    order = ["domain_down", "durability_critical", "durability_at_risk", "correlated_batch",
             "placement_violation", "patch_overdue"]
    out.sort(key=lambda a: (a["severity"] != "page", order.index(a["kind"])))
    for i, a in enumerate(out, 1):
        a["id"] = f"E{i}"
    return out


def metrics_text(f: Fleet) -> str:
    lines = ["# TYPE vault_spare_shards gauge"]
    rows = scoreboard(f)
    lines += [f'vault_spare_shards{{vault="{r["vault"]}"}} {r["margin"]}' for r in rows]
    lines.append("# TYPE vault_max_shards_per_rack gauge")
    lines += [f'vault_max_shards_per_rack{{vault="{r["vault"]}"}} {r["max_shards_per_rack"]}'
              for r in rows]
    lines.append("# TYPE pod_up gauge")
    lines += [f'pod_up{{pod="{p.id}",vault="{p.vault}",rack="{p.rack}"}} {int(p.up)}'
              for p in f.pods.values()]
    return "\n".join(lines) + "\n"


ALERT_RULES = f"""groups:
- name: storage-vaults
  rules:
  - alert: VaultNoSpareShards
    expr: vault_spare_shards <= 0
    labels: {{severity: page}}
  - alert: VaultOneSpareShard
    expr: vault_spare_shards == 1
    for: 5m
    labels: {{severity: page}}
  - alert: RackDown
    expr: count by (rack) (pod_up == 0) >= 3
    labels: {{severity: page}}
  - alert: VaultPlacementViolation
    expr: vault_max_shards_per_rack > {PARITY}
    labels: {{severity: ticket}}
"""
