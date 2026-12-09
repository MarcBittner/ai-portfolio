"""Rules for the compute layer that hosts and deploys untrusted AI agents."""

from __future__ import annotations

import copy

from .base import finding

TITLE = "Agent runtime isolation reviewer"
TAGLINE = (
    "Reviews the compute pools of a platform that hosts AI agents. Code finds the isolation, start-up and "
    "resilience problems; a model explains them; an infrastructure engineer approves each change."
)
COLUMNS = [
    "name",
    "isolation",
    "runs_untrusted",
    "cold_start_ms",
    "cold_start_slo_ms",
    "egress_policy",
    "regions",
    "image_layers",
    "build_cache",
    "durable_deploys",
]
MICROVM_COLD_START_PENALTY_MS = 150
MAX_LAYERS = 20

RULES = {
    "RT-ISO-001": {
        "title": "Untrusted code in a shared-kernel container",
        "severity": 3,
        "meaning": "a container escape in one agent exposes every other tenant on the host",
    },
    "RT-NET-001": {
        "title": "Untrusted workload with open egress",
        "severity": 3,
        "meaning": "an agent can send data anywhere or attack other networks",
    },
    "RT-COLD-001": {
        "title": "Cold start slower than its target",
        "severity": 2,
        "meaning": "agents feel slow to wake and users wait on infrastructure",
    },
    "RT-REG-001": {
        "title": "Pool runs in a single region",
        "severity": 2,
        "meaning": "a regional outage takes the whole pool down",
    },
    "RT-BLD-001": {
        "title": "Many image layers and no build cache",
        "severity": 1,
        "meaning": "builds and pulls are slow, which also slows cold starts",
    },
    "RT-ORCH-001": {
        "title": "Deployments are not durable workflows",
        "severity": 2,
        "meaning": "a crash in the middle of a deploy leaves an agent half-deployed",
    },
}


def _p(name, iso, untrusted, cold, slo, egress, regions, layers, cache, durable):
    return {
        "name": name,
        "isolation": iso,
        "runs_untrusted": untrusted,
        "cold_start_ms": cold,
        "cold_start_slo_ms": slo,
        "egress_policy": egress,
        "regions": regions,
        "image_layers": layers,
        "build_cache": cache,
        "durable_deploys": durable,
    }


CASES = {
    "main": {
        "label": "Agent hosting platform, 6 pools (several problems)",
        "items": [
            _p("agents-prod-us", "firecracker", True, 180, 250, "allowlist", 3, 12, True, True),
            _p("agents-sandbox", "container", True, 120, 250, "open", 2, 30, False, True),
            _p("agents-eu", "gvisor", True, 400, 250, "allowlist", 1, 8, True, False),
            _p("build-workers", "container", False, 900, 1000, "open", 1, 25, False, True),
            _p("internal-tools", "container", True, 50, 250, "none", 2, 5, True, True),
            _p("edge-pop", "firecracker", True, 250, 250, "allowlist", 4, 20, False, True),
        ],
    },
    "clean": {
        "label": "Same platform after fixes (no findings)",
        "items": [
            _p("agents-prod-us", "firecracker", True, 180, 250, "allowlist", 3, 12, True, True),
            _p("edge-pop", "firecracker", True, 250, 250, "allowlist", 4, 20, False, True),
        ],
    },
    "holdout": {
        "label": "Edge cases: exact limits, microVM start penalty",
        "items": [
            _p("edge-trial", "container", True, 100, 250, "open", 2, 21, True, True),
            _p("eu-burst", "gvisor", True, 251, 250, "allowlist", 2, 4, True, True),
            _p("batch-builders", "firecracker", False, 10, 20, "open", 1, 21, False, False),
        ],
    },
}

EXPECTED = {
    "main": {
        "RT-ISO-001:agents-sandbox",
        "RT-NET-001:agents-sandbox",
        "RT-BLD-001:agents-sandbox",
        "RT-COLD-001:agents-eu",
        "RT-REG-001:agents-eu",
        "RT-ORCH-001:agents-eu",
        "RT-REG-001:build-workers",
        "RT-BLD-001:build-workers",
        "RT-ISO-001:internal-tools",
    },
    "clean": set(),
    "holdout": {
        "RT-ISO-001:edge-trial",
        "RT-NET-001:edge-trial",
        "RT-COLD-001:eu-burst",
        "RT-REG-001:batch-builders",
        "RT-ORCH-001:batch-builders",
        "RT-BLD-001:batch-builders",
    },
}


def check(items: list[dict]) -> list[dict]:
    out = []
    for p in items:
        n = p["name"]
        if p["runs_untrusted"] and p["isolation"] == "container":
            new = p["cold_start_ms"] + MICROVM_COLD_START_PENALTY_MS
            blocked = (
                f"microVM isolation adds {MICROVM_COLD_START_PENALTY_MS} ms and would break the "
                f"{p['cold_start_slo_ms']} ms cold-start target"
                if new > p["cold_start_slo_ms"]
                else None
            )
            out.append(
                finding(
                    RULES,
                    "RT-ISO-001",
                    n,
                    {"isolation": "container", "cold_start_ms": p["cold_start_ms"]},
                    "move the pool to Firecracker microVMs",
                    blocked,
                )
            )
        if p["runs_untrusted"] and p["egress_policy"] == "open":
            out.append(finding(RULES, "RT-NET-001", n, {"egress_policy": "open"}, "restrict egress to an allowlist"))
        if p["cold_start_ms"] > p["cold_start_slo_ms"]:
            out.append(
                finding(
                    RULES,
                    "RT-COLD-001",
                    n,
                    {"cold_start_ms": p["cold_start_ms"], "cold_start_slo_ms": p["cold_start_slo_ms"]},
                    "restore from a memory snapshot instead of booting",
                )
            )
        if p["regions"] < 2:
            out.append(finding(RULES, "RT-REG-001", n, {"regions": p["regions"]}, "add a second region"))
        if p["image_layers"] > MAX_LAYERS and not p["build_cache"]:
            out.append(
                finding(
                    RULES,
                    "RT-BLD-001",
                    n,
                    {"image_layers": p["image_layers"], "build_cache": False},
                    "enable the build cache and flatten the image",
                )
            )
        if not p["durable_deploys"]:
            out.append(
                finding(RULES, "RT-ORCH-001", n, {"durable_deploys": False}, "run deployments as durable, resumable workflows")
            )
    return out


def apply_fix(items: list[dict], rule: str, subject: str) -> list[dict]:
    out = copy.deepcopy(items)
    p = next(x for x in out if x["name"] == subject)
    if rule == "RT-ISO-001":
        p["isolation"] = "firecracker"
        p["cold_start_ms"] += MICROVM_COLD_START_PENALTY_MS
    elif rule == "RT-NET-001":
        p["egress_policy"] = "allowlist"
    elif rule == "RT-COLD-001":
        p["cold_start_ms"] = round(p["cold_start_slo_ms"] * 0.8)
    elif rule == "RT-REG-001":
        p["regions"] = 2
    elif rule == "RT-BLD-001":
        p["build_cache"] = True
    elif rule == "RT-ORCH-001":
        p["durable_deploys"] = True
    return out
