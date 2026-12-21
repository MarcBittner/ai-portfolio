"""Incident diagnosis from service logs and a Terraform plan or Pulumi preview. Rules decide the
cause and quote the evidence lines; a model may only explain what the rules found."""

from __future__ import annotations

import re
from typing import Any

RULES: list[tuple[str, re.Pattern[str], str]] = [
    ("redis_maxclients", re.compile(r"max number of clients reached|pool timeout|too many connections", re.I),
     "ElastiCache Redis hit its max clients or connection pool limit. Add shards with cluster mode or "
     "lower per-pod pooling, and check for a leaked connection."),
    ("kafka_partition_skew", re.compile(r"lag [\d,]+ on partition|partition \d+ lag|offsetoutofrangeexception|"
                                        r"consumer group .*lag", re.I),
     "One Kafka (MSK) partition is hot and its consumer group is behind. Increase partitions and re-key the "
     "producer; keep min.insync.replicas at 2."),
    ("cockroach_hotspot", re.compile(r"transactionretrywithprotorefresherror|restart transaction|"
                                     r"transaction deadline exceeded|leaseholder", re.I),
     "CockroachDB transactions are retrying on a leaseholder hotspot. Split the hot range and rebalance "
     "leases; keep 3 replicas spread across 3 availability zones."),
    ("temporal_starved", re.compile(r"scheduletostart timeout|workflow task timeout|task queue .*backlog|"
                                    r"no pollers", re.I),
     "Temporal workers are starved on the task queue. Scale the worker deployment and set a task-queue "
     "rate limit above the burst."),
    ("eks_oom", re.compile(r"oomkilled|exit code:? 137|out of memory: kill", re.I),
     "The pod hit its memory limit. Raise the container limit or cap the process, and check pod headroom."),
    ("irsa_denied", re.compile(r"accessdenied|webidentityerr|invalididentitytoken|"
                               r"sts: ?assumerolewithwebidentity (?:denied|failed)", re.I),
     "The pod's IRSA role lacks the permission, or its trust policy does not match the service account."),
]

PLAN_TF = re.compile(r"Plan:\s*(\d+) to add,\s*(\d+) to change,\s*(\d+) to destroy")
PLAN_PULUMI = re.compile(r"Resources:\s*(?:(\d+) to create[^\n]*)?\s*(?:\n\s*[+~-]+\s*(\d+) to create)?", re.I)
PULUMI_COUNTS = re.compile(r"(?m)^\s*[+~-]+\s*(\d+) to (create|update|delete)\b")
REPLACE_TF = re.compile(r"^\s*#\s+(\S+)\s+must be replaced", re.M)
REPLACE_PULUMI = re.compile(r"(?m)^\s*(?:\+-|-\+)\s+(\S+)")
STATEFUL = ("volume", "persistent_volume", "pvc", "msk_topic", "topic", "replication_group", "disk")


def parse_plan(plan: str) -> dict[str, Any]:
    m = PLAN_TF.search(plan)
    if m:
        add, chg, dest = (int(x) for x in m.groups())
    else:
        counts = {"create": 0, "update": 0, "delete": 0}
        for n, kind in PULUMI_COUNTS.findall(plan):
            counts[kind] = int(n)
        if PLAN_PULUMI.search(plan):
            add, chg, dest = counts["create"], counts["update"], counts["delete"]
        else:
            add, chg, dest = 0, 0, 0
    replaced = REPLACE_TF.findall(plan) + REPLACE_PULUMI.findall(plan)
    stateful = [r for r in replaced if any(s in r.lower() for s in STATEFUL)]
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
        cause = "plan_replaces_stateful"
    fix = next((r[2] for r in RULES if r[0] == cause), None)
    if cause == "plan_replaces_stateful":
        fix = ("Applying this plan would replace a stateful resource. Stop, pin the changed argument or import "
               "the resource before applying.")
    risk = "none"
    if p and p["stateful_replace"]:
        risk = "data loss: " + ", ".join(p["stateful_replace"])
    elif p and p["destroy"]:
        risk = f"{p['destroy']} resource(s) destroyed"
    return {"cause": cause,
            "confidence": "high" if cause and len(hits.get(cause, [])) >= 2 else
            ("medium" if cause else "none"),
            "evidence": hits.get(cause, [])[:4], "other_causes": sorted(set(hits) - {cause}),
            "plan": p, "plan_risk": risk, "fix": fix, "log_lines": len(lines)}


SAMPLES: dict[str, dict[str, str]] = {
    "auth-503": {
        "title": "card-auth-api 503s during the morning burst",
        "logs": """2026-12-18T14:02:11Z card-auth-api-7f3a WARN redis: pool timeout after 250ms
2026-12-18T14:02:11Z card-auth-api-7f3a ERROR redis: ERR max number of clients reached
2026-12-18T14:02:12Z card-auth-api-7f3a WARN retrying request id=8841 attempt 1
2026-12-18T14:02:12Z card-auth-api-7f3a ERROR redis: pool timeout after 250ms
2026-12-18T14:02:13Z card-auth-api-7f3a ERROR redis: ERR max number of clients reached
2026-12-18T14:02:13Z alb: 503 upstream card-auth-api health check slow""",
        "plan": "",
    },
    "settlement-lag": {
        "title": "card-settlement workflows stuck in the queue",
        "logs": """2026-12-18T16:20:01Z temporal-frontend WARN task queue card-settlement backlog 14200
2026-12-18T16:20:04Z settlement-worker INFO poller started on card-settlement
2026-12-18T16:20:09Z temporal-frontend WARN ScheduleToStart timeout on card-settlement workflow run 9d31
2026-12-18T16:20:12Z temporal-frontend WARN ScheduleToStart timeout on card-settlement workflow run 9d32
2026-12-18T16:20:18Z settlement-worker ERROR workflow task timeout after 10s""",
        "plan": "",
    },
    "ledger-plan": {
        "title": "release plan about to replace a CockroachDB volume",
        "logs": """2026-12-18T18:01:02Z release INFO terraform plan started for ledger-svc
2026-12-18T18:01:09Z release WARN plan touches stateful resources
2026-12-18T18:01:11Z release INFO dry run passed""",
        "plan": """Terraform will perform the following actions:

  # kubernetes_persistent_volume_claim.cockroach-data-0 must be replaced
-/+ resource "kubernetes_persistent_volume_claim" "cockroach-data-0" {
      ~ spec {
          ~ storage_class_name = "gp2" -> "gp3" # forces replacement
        }
    }

Plan: 1 to add, 1 to change, 1 to destroy.""",
    },
    "kafka-backlog": {
        "title": "card-auth-events consumer group falling behind",
        "logs": """2026-12-18T11:45:00Z kafka-consumer INFO consumer group card-events rebalanced
2026-12-18T11:45:03Z kafka-consumer WARN consumer group card-events lag 48210 on partition 0
2026-12-18T11:45:08Z kafka-consumer WARN consumer group card-events lag 51780 on partition 0
2026-12-18T11:45:10Z kafka-consumer WARN partition 0 fetch took 820ms""",
        "plan": "",
    },
    "cockroach-retry": {
        "title": "ledger-svc writes failing under burst",
        "logs": """2026-12-18T09:12:01Z ledger-svc ERROR restart transaction: TransactionRetryWithProtoRefreshError
2026-12-18T09:12:01Z ledger-svc WARN leaseholder moved during transaction on ledger_range_044
2026-12-18T09:12:04Z ledger-svc ERROR transaction deadline exceeded after 2s
2026-12-18T09:12:09Z ledger-svc ERROR restart transaction: TransactionRetryWithProtoRefreshError""",
        "plan": "",
    },
    "eks-oom": {
        "title": "fraud worker restarting after deploy",
        "logs": """2026-12-18T08:30:00Z kubelet INFO Started container risk-worker
2026-12-18T08:30:14Z kubelet WARN Container risk-worker terminated: OOMKilled
2026-12-18T08:30:14Z kubelet WARN exit code: 137
2026-12-18T08:30:20Z kubelet INFO Back-off restarting failed container""",
        "plan": "",
    },
    "irsa-rollout": {
        "title": "new namespace cannot read its secret or assume a role",
        "logs": """2026-12-18T07:15:00Z card-auth-api ERROR AccessDenied: not authorized to perform secretsmanager:GetSecretValue
2026-12-18T07:15:01Z card-auth-api ERROR WebIdentityErr: failed to retrieve credentials
2026-12-18T07:15:01Z sts: AssumeRoleWithWebIdentity denied for service account payments/card-auth-api""",
        "plan": "",
    },
}
