from __future__ import annotations

import re

CLUSTER_SLOTS = 32
MAX_RPO_SECONDS = 300

SAMPLE = '''tenant "orders" {
  task_slots          = 8
  checkpoint_interval = 60
  state_backend       = "rocksdb"
  alarm               = true
}

tenant "live-bids" {
  task_slots          = 12
  checkpoint_interval = 30
  state_backend       = "rocksdb"
  alarm               = true
}

tenant "ml-features" {
  task_slots          = 16
  checkpoint_interval = 900
  state_backend       = "heap"
}
'''

BLOCK = re.compile(r'tenant\s+"([^"]+)"\s*\{(.*?)\}', re.S)
ATTR = re.compile(r'(\w+)\s*=\s*("?)([^"\n]+)\2')


def parse(src: str) -> list[dict]:
    out = []
    for name, body in BLOCK.findall(src):
        attrs = {k: (int(v) if v.strip().isdigit() else (v.strip() == "true" if v.strip() in ("true", "false") else v.strip())) for k, _, v in ATTR.findall(body)}
        out.append({"name": name, **attrs})
    return out


def plan(src: str) -> dict:
    tenants = parse(src)
    findings = []
    total = sum(t.get("task_slots", 0) for t in tenants)
    if total > CLUSTER_SLOTS:
        findings.append({"severity": "error", "tenant": "*", "rule": "slots-oversubscribed", "text": f"{total} slots requested, cluster has {CLUSTER_SLOTS}"})
    for t in tenants:
        n = t["name"]
        if "checkpoint_interval" not in t:
            findings.append({"severity": "error", "tenant": n, "rule": "no-checkpoint", "text": "no checkpoint_interval: a failure loses all state"})
        elif t["checkpoint_interval"] > MAX_RPO_SECONDS:
            findings.append({"severity": "error", "tenant": n, "rule": "rpo-exceeded", "text": f"checkpoint every {t['checkpoint_interval']}s exceeds the {MAX_RPO_SECONDS}s recovery target"})
        if t.get("state_backend") == "heap":
            findings.append({"severity": "warn", "tenant": n, "rule": "heap-state", "text": "heap state backend: state size is bounded by memory and checkpoints are slow"})
        if not t.get("alarm"):
            findings.append({"severity": "error", "tenant": n, "rule": "no-alarm", "text": "no freshness alarm: an SLO breach would not page anyone"})
        if t.get("task_slots", 0) == 0:
            findings.append({"severity": "error", "tenant": n, "rule": "no-slots", "text": "task_slots missing or zero"})
    return {"tenants": len(tenants), "slots_requested": total, "cluster_slots": CLUSTER_SLOTS, "findings": findings, "apply": not any(f["severity"] == "error" for f in findings)}
