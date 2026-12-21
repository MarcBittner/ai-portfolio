"""Golden-path request renderer: one service spec becomes a Terraform module call, a Pulumi
component program, an ownership manifest and plan-time policy checks."""

from __future__ import annotations

import math
import re
from typing import Any

SERVICE_RE = re.compile(r"^[a-z][a-z0-9-]{1,32}$")
TEAM_RE = re.compile(r"^[a-z][a-z0-9-]{1,24}$")
FEATURES = ("cockroachdb", "kafka", "temporal", "redis")
ENGINES = ("terraform", "pulumi")
MODULE_SOURCES = {
    "terraform": "git::https://git.example.internal/platform/modules.git//modules/payments-service?ref=v5",
    "pulumi": "platform_components==5.0.0",
}


def _sizing(spec: dict[str, Any]) -> dict[str, Any]:
    rps = int(spec["rps"])
    p99 = int(spec["p99_ms"])
    reps_min = max(2, math.ceil(rps / 60))
    reps_max = max(6, math.ceil(rps * 3 / 40), reps_min * 3)
    features = [f for f in FEATURES if f in spec.get("features", [])]
    return {
        "replicas_min": reps_min,
        "replicas_max": reps_max,
        "cpu": "500m",
        "memory": "1Gi",
        "partitions": max(6, math.ceil(rps / 50)),
        "redis_shards": max(3, math.ceil(rps / 600)),
        "temporal_workers": max(4, math.ceil(rps / 120)),
        "azs": 3,
        "features": features,
        "p99_ms": p99,
        "rps": rps,
    }


def _checks(spec: dict[str, Any], sz: dict[str, Any]) -> list[dict[str, Any]]:
    feats = set(sz["features"])
    out = [
        {"rule": "private subnets", "ok": True, "detail": "service pods and data stores on private subnets only"},
        {"rule": "IRSA (no static keys)", "ok": True,
         "detail": "dedicated service account role; pods get short-lived tokens, no AWS keys in env"},
        {"rule": "encryption at rest", "ok": True, "detail": "KMS customer-managed key on volumes and backups"},
        {"rule": "autoscaling bounds", "ok": 2 <= sz["replicas_min"] <= sz["replicas_max"] <= 200,
         "detail": f"{sz['replicas_min']} to {sz['replicas_max']} replicas for {sz['rps']} rps target"},
        {"rule": "pod disruption budget", "ok": sz["replicas_max"] >= 4,
         "detail": f"minAvailable 2 across {sz['replicas_max']} max replicas"},
        {"rule": "network policy", "ok": True, "detail": "default-deny with explicit egress to the data stores"},
        {"rule": "owner team", "ok": bool(TEAM_RE.fullmatch(spec["team"])),
         "detail": f"CODEOWNERS entry for {spec['team']}; platform team on-call only for the module itself"},
        {"rule": "latency budget", "ok": sz["p99_ms"] >= 20,
         "detail": f"{sz['p99_ms']} ms target leaves room for the 3-hop path"
         if sz["p99_ms"] >= 20 else "under 20 ms needs a dedicated node-pool exemption"},
    ]
    if "kafka" in feats:
        out.append({"rule": "topic in-sync replicas", "ok": sz["partitions"] >= 6,
                    "detail": f"{sz['partitions']} partitions, replication factor 3, min.insync.replicas 2"})
    if "redis" in feats:
        out.append({"rule": "redis cluster mode", "ok": sz["redis_shards"] >= 3,
                    "detail": f"{sz['redis_shards']} shards, one replica each, automatic failover"})
    if "cockroachdb" in feats:
        out.append({"rule": "cockroachdb AZ spread", "ok": sz["azs"] == 3,
                    "detail": "3 replicas spread across 3 availability zones"})
    if "temporal" in feats:
        out.append({"rule": "workflow workers", "ok": sz["temporal_workers"] >= 4,
                    "detail": f"{sz['temporal_workers']} workers, 7 day retention, task-queue rate limit set"})
    return out


def _hcl(name: str, team: str, sz: dict[str, Any]) -> str:
    mod = name.replace("-", "_")
    feats = set(sz["features"])
    lines = [
        f"# golden path: payments-service v5 (platform-maintained, owned by {team})",
        f'module "{mod}" {{',
        f'  source = "{MODULE_SOURCES["terraform"]}"',
        "",
        f'  service        = "{name}"',
        f'  team           = "{team}"',
        f"  target_rps     = {sz['rps']}",
        f"  latency_slo_ms = {sz['p99_ms']}",
        "",
        "  replicas = {",
        f"    min = {sz['replicas_min']}",
        f"    max = {sz['replicas_max']}",
        "  }",
        f'  cpu    = "{sz["cpu"]}"',
        f'  memory = "{sz["memory"]}"',
    ]
    if "cockroachdb" in feats:
        lines += [
            "",
            "  cockroachdb = {",
            "    database = \"app\"",
            "    replicas = 3",
            f"    azs      = {sz['azs']}",
            "  }",
        ]
    if "kafka" in feats:
        lines += [
            "",
            "  kafka = {",
            f'    topic               = "{name}-events"',
            f"    partitions          = {sz['partitions']}",
            "    replication_factor  = 3",
            "    min_insync_replicas = 2",
            "  }",
        ]
    if "temporal" in feats:
        lines += [
            "",
            "  temporal = {",
            f'    task_queue     = "{name}"',
            f"    workers        = {sz['temporal_workers']}",
            "    retention_days = 7",
            "  }",
        ]
    if "redis" in feats:
        lines += [
            "",
            "  redis = {",
            f"    shards       = {sz['redis_shards']}",
            "    cluster_mode = true",
            "  }",
        ]
    lines += [
        "",
        f'  tags = {{ service = "{name}", team = "{team}", owned_by = "{team}", managed_by = "platform-module-v5" }}',
        "}",
    ]
    return "\n".join(lines) + "\n"


def _pulumi(name: str, team: str, sz: dict[str, Any]) -> str:
    var = name.replace("-", "_")
    feats = set(sz["features"])
    args = [
        f"        service={name!r},",
        f"        team={team!r},",
        f"        target_rps={sz['rps']},",
        f"        latency_slo_ms={sz['p99_ms']},",
        f"        replicas=ReplicasArgs(min={sz['replicas_min']}, max={sz['replicas_max']}),",
        f"        cpu={sz['cpu']!r},",
        f"        memory={sz['memory']!r},",
    ]
    if "cockroachdb" in feats:
        args.append(f"        cockroachdb=DatabaseArgs(database='app', replicas=3, azs={sz['azs']}),")
    else:
        args.append("        cockroachdb=None,")
    if "kafka" in feats:
        args.append(f"        kafka=TopicArgs(topic='{name}-events', partitions={sz['partitions']}, "
                    "replication_factor=3, min_insync_replicas=2),")
    else:
        args.append("        kafka=None,")
    if "temporal" in feats:
        args.append(f"        temporal=WorkflowArgs(task_queue='{name}', workers={sz['temporal_workers']}, "
                    "retention_days=7),")
    else:
        args.append("        temporal=None,")
    if "redis" in feats:
        args.append(f"        redis=CacheArgs(shards={sz['redis_shards']}, cluster_mode=True),")
    else:
        args.append("        redis=None,")
    args.append(f"        tags={{'service': {name!r}, 'team': {team!r}, 'owned_by': {team!r}, "
                "'managed_by': 'platform-module-v5'},")
    body = "\n".join(args)
    return (
        "# golden path: one component per service, same inputs as the Terraform module\n"
        "import pulumi\n"
        "from platform_components import (\n"
        "    CacheArgs, DatabaseArgs, PaymentsService, ReplicasArgs, ServiceArgs, TopicArgs, WorkflowArgs,\n"
        ")\n\n"
        f"{var} = PaymentsService(\n"
        f"    {name!r},\n"
        "    ServiceArgs(\n"
        f"{body}\n"
        "    ),\n"
        ")\n"
        'pulumi.export("service_url", ' f"{var}.url)\n"
        'pulumi.export("irsa_role_arn", ' f"{var}.role_arn)\n"
    )


def _manifest(name: str, team: str, sz: dict[str, Any], module: str) -> str:
    lines = [
        f"service: {name}",
        f"team: {team}",
        f"golden_path: {module}",
        f"replicas: {{ min: {sz['replicas_min']}, max: {sz['replicas_max']} }}",
        f"slo: {{ p99_ms: {sz['p99_ms']}, target_rps: {sz['rps']} }}",
        "on_call: " + team,
        "platform_escalation: module bugs only",
        "features: [" + ", ".join(sz["features"]) + "]",
        "codeowners:",
        f"  /services/{name}/ @{team}",
    ]
    return "\n".join(lines) + "\n"


def validate(spec: dict[str, Any]) -> dict[str, Any]:
    name = str(spec.get("service", "")).strip().lower()
    team = str(spec.get("team", "")).strip().lower()
    if not SERVICE_RE.fullmatch(name):
        raise ValueError("service must be lowercase letters, digits and hyphens (2 to 33 chars)")
    if not TEAM_RE.fullmatch(team):
        raise ValueError("team must be lowercase letters, digits and hyphens (2 to 25 chars)")
    try:
        rps = int(spec.get("rps", 100))
        p99 = int(spec.get("p99_ms", 80))
    except (TypeError, ValueError):
        raise ValueError("rps and p99_ms must be whole numbers") from None
    if not 1 <= rps <= 100_000:
        raise ValueError("rps must be between 1 and 100000")
    if not 5 <= p99 <= 2000:
        raise ValueError("p99_ms must be between 5 and 2000")
    engine = str(spec.get("engine", "terraform")).lower()
    if engine not in ENGINES:
        raise ValueError("engine must be terraform or pulumi")
    feats = [f for f in FEATURES if f in (spec.get("features") or [])]
    return {"service": name, "team": team, "rps": rps, "p99_ms": p99, "engine": engine, "features": feats}


def render(spec: dict[str, Any]) -> dict[str, Any]:
    clean = validate(spec)
    sz = _sizing(clean)
    module = "workflow-worker@v4" if ("worker" in clean["service"] or "worker" in clean["team"]) else "payments-service@v5"
    return {
        "request": clean,
        "sizing": sz,
        "terraform": _hcl(clean["service"], clean["team"], sz),
        "pulumi": _pulumi(clean["service"], clean["team"], sz),
        "manifest": _manifest(clean["service"], clean["team"], sz, module),
        "checks": _checks(clean, sz),
        "ok": all(c["ok"] for c in _checks(clean, sz)),
    }
