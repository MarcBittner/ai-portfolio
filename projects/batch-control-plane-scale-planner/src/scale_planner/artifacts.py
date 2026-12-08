"""Review-ready sketches of the AWS and Kubernetes changes in a plan. Never applied."""

from __future__ import annotations

from .model import HEADROOM, MAX_PODS, Plan


def render(plan: Plan) -> str:
    out = ["# Sketch for review. Nothing here is applied."]
    if "redis_dispatch" in plan.levers:
        out.append('''
resource "aws_elasticache_replication_group" "dispatch" {
  replication_group_id       = "job-dispatch"
  engine                     = "redis"
  node_type                  = "cache.r7g.xlarge"
  num_cache_clusters         = 3
  automatic_failover_enabled = true
  transit_encryption_enabled = true
  at_rest_encryption_enabled = true
}''')
    if "connection_pooler" in plan.levers:
        out.append('''
resource "aws_db_proxy" "jobs" {
  name          = "jobs-pooler"
  engine_family = "POSTGRESQL"
  require_tls   = true
  # role_arn, auth and vpc_subnet_ids come from the platform module
}''')
    if plan.shards > 1:
        out.append(f"\n# Vitess: {plan.shards} shards keyed on loan_id; move one table group at a time.")
    if "worker_autoscale" in plan.levers:
        out.append(f'''
---
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata: {{name: job-workers}}
spec:
  scaleTargetRef: {{name: job-workers}}
  minReplicaCount: 100
  maxReplicaCount: {MAX_PODS}
  triggers:
    - type: redis-streams
      metadata:
        stream: jobs
        consumerGroup: workers
        lagCount: "{int(20 * HEADROOM)}"''')
    return "\n".join(out)
