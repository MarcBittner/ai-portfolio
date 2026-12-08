"""Workspace diagnosis from provisioning logs and a Terraform plan. Rules decide the cause and
quote the evidence lines; a model may only explain what the rules found."""

from __future__ import annotations

import re
from typing import Any

RULES: list[tuple[str, re.Pattern[str], str]] = [
    ("image_pull_rate_limit", re.compile(r"toomanyrequests|429 too many requests|pull rate limit", re.I),
     "Anonymous pulls from the public registry are rate limited. Pull through a private cache or "
     "authenticate the pull."),
    ("oom_killed", re.compile(r"oomkilled|exit code:? 137|out of memory: kill", re.I),
     "The workspace container hit its memory limit. Raise the limit in the template or cap the process."),
    ("volume_quota", re.compile(r"exceeded quota|unbound immediate persistentvolumeclaims|"
                                r"persistentvolumeclaim .* is pending", re.I),
     "The namespace has no storage quota left for the home volume. Raise the quota or clean old volumes."),
    ("iam_denied", re.compile(r"accessdenied|assumerolewithwebidentity|not authorized to perform", re.I),
     "The workspace's service account role lacks the permission or the trust policy does not match."),
    ("network_timeout", re.compile(r"i/o timeout|no route to host|context deadline exceeded|"
                                   r"connection timed out", re.I),
     "Traffic to a dependency is dropped. Check security groups, network policy and DNS for that host."),
]
PLAN_SUMMARY = re.compile(r"Plan:\s*(\d+) to add,\s*(\d+) to change,\s*(\d+) to destroy")
REPLACE = re.compile(r"^\s*#\s+(\S+)\s+must be replaced", re.M)
STATEFUL = ("volume", "persistent_volume", "pvc", "disk")


def parse_plan(plan: str) -> dict[str, Any]:
    m = PLAN_SUMMARY.search(plan)
    add, chg, dest = (int(x) for x in m.groups()) if m else (0, 0, 0)
    replaced = REPLACE.findall(plan)
    stateful = [r for r in replaced if any(s in r for s in STATEFUL)]
    return {"add": add, "change": chg, "destroy": dest, "replaced": replaced, "stateful_replace": stateful}


def diagnose(logs: str, plan: str = "") -> dict[str, Any]:
    lines = logs.splitlines()
    hits: dict[str, list[dict[str, Any]]] = {}
    for i, line in enumerate(lines, 1):
        if line.lstrip().startswith("#"):
            continue
        for cause, rx, _ in RULES:
            if rx.search(line):
                hits.setdefault(cause, []).append({"line": i, "text": line.strip()[:200]})
    p = parse_plan(plan) if plan.strip() else None
    cause = max(hits, key=lambda c: (len(hits[c]), -[r[0] for r in RULES].index(c)), default=None)
    if cause is None and p and p["stateful_replace"]:
        cause = "plan_replaces_volume"
    fix = next((r[2] for r in RULES if r[0] == cause), None)
    if cause == "plan_replaces_volume":
        fix = "Applying this plan would destroy a home volume. Stop, pin the changed argument or import the volume."
    risk = "none"
    if p and p["stateful_replace"]:
        risk = "data loss: " + ", ".join(p["stateful_replace"])
    elif p and p["destroy"]:
        risk = f"{p['destroy']} resource(s) destroyed"
    return {"cause": cause, "confidence": "high" if cause and len(hits.get(cause, [])) >= 2 else
            ("medium" if cause else "none"),
            "evidence": hits.get(cause, [])[:4], "other_causes": sorted(set(hits) - {cause}),
            "plan": p, "plan_risk": risk, "fix": fix, "log_lines": len(lines)}


SAMPLES: dict[str, dict[str, str]] = {
    "ds-03": {
        "title": "ds-03 (data-science) stuck in Provisioning for 11 minutes",
        "logs": """2026-12-01T09:14:02Z coder-provisioner: starting build 8841 for ds-03
2026-12-01T09:14:09Z kubelet: Pulling image "registry.example/ds/notebook:7.4"
2026-12-01T09:14:11Z kubelet: Failed to pull image: toomanyrequests: You have reached your pull rate limit
2026-12-01T09:14:11Z kubelet: Error: ErrImagePull
2026-12-01T09:14:41Z kubelet: Back-off pulling image: 429 Too Many Requests
2026-12-01T09:15:31Z kubelet: Back-off pulling image: 429 Too Many Requests
2026-12-01T09:25:02Z coder-provisioner: build 8841 timed out after 660s""",
        "plan": """# kubernetes_pod.main will be updated in-place
Plan: 0 to add, 1 to change, 0 to destroy.""",
    },
    "go-07": {
        "title": "go-07 (go-backend) rebuild after the template update is waiting on a plan",
        "logs": """2026-12-01T10:02:11Z coder-provisioner: starting build 8870 for go-07
2026-12-01T10:02:13Z terraform: refreshing state
2026-12-01T10:02:19Z terraform: plan complete, 1 resource requires replacement
2026-12-01T10:02:19Z coder-provisioner: waiting for operator approval""",
        "plan": """  # kubernetes_persistent_volume_claim.home must be replaced
-/+ resource "kubernetes_persistent_volume_claim" "home" {
      ~ storage_class_name = "gp2" -> "gp3" # forces replacement
    }
  # kubernetes_pod.main will be updated in-place
Plan: 1 to add, 1 to change, 1 to destroy.""",
    },
    "agt-02": {
        "title": "agt-02 (agent-sandbox) crash-looping after start",
        "logs": """2026-12-01T11:40:00Z kubelet: Started container agent
2026-12-01T11:41:12Z kubelet: Container agent terminated: OOMKilled
2026-12-01T11:41:13Z kubelet: Container agent exit code: 137
2026-12-01T11:41:30Z kubelet: Back-off restarting failed container
2026-12-01T11:42:44Z kubelet: Container agent terminated: OOMKilled
2026-12-01T11:42:45Z kubelet: Container agent exit code: 137""",
        "plan": "",
    },
}
