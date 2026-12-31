"""The pull request a request turns into. Every name in it has passed the name rule."""


def build(q, s):
    team, topic = q["team"], q["topic"]
    app = topic.split(".")[1]
    budget = 1 - q["availability_slo"] / 100
    return {
        "topic.tf": f'''resource "kafka_topic" "{topic.replace(".", "_")}" {{
  name               = "{topic}"
  partitions         = {q["partitions"]}
  replication_factor = {q["replication_factor"]}

  config = {{
    "min.insync.replicas"            = "{q["min_insync_replicas"]}"
    "retention.ms"                   = "{q["retention_hours"] * 3600000}"
    "unclean.leader.election.enable" = "false"
  }}

  lifecycle {{
    prevent_destroy = true
  }}
}}
''',
        "iam.tf": f'''data "aws_iam_policy_document" "{team}_{app}" {{
  statement {{
    actions   = ["kafka-cluster:Connect"]
    resources = [var.cluster_arn]
  }}
  statement {{
    actions = [
      "kafka-cluster:DescribeTopic",
      "kafka-cluster:ReadData",
      "kafka-cluster:WriteData",
    ]
    resources = ["${{var.topic_arn_prefix}}/{topic}"]
  }}
  statement {{
    actions   = ["kafka-cluster:AlterGroup", "kafka-cluster:DescribeGroup"]
    resources = ["${{var.group_arn_prefix}}/{team}.*"]
  }}
}}
''',
        "namespace.yaml": f'''apiVersion: v1
kind: Namespace
metadata:
  name: "{team}"
  labels: {{owner: "{team}", cost-center: "{team}"}}
---
apiVersion: v1
kind: ResourceQuota
metadata: {{name: "{team}-quota", namespace: "{team}"}}
spec:
  hard:
    requests.cpu: "{q["max_pods"] * q["cpu_per_pod"]:g}"
    requests.memory: {round(q["max_pods"] * q["mem_gib_per_pod"] * 1024)}Mi
    pods: "{q["max_pods"] + 2}"
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata: {{name: "{app}", namespace: "{team}"}}
spec:
  maxUnavailable: 1
  selector: {{matchLabels: {{app: "{app}"}}}}
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata: {{name: "{app}", namespace: "{team}"}}
spec:
  scaleTargetRef: {{apiVersion: apps/v1, kind: Deployment, name: "{app}"}}
  minReplicas: {q["pods"]}
  maxReplicas: {q["max_pods"]}
  metrics:
    - type: Resource
      resource: {{name: cpu, target: {{type: Utilization, averageUtilization: 70}}}}
''',
        "alerts.yaml": f'''groups:
  - name: "{topic}"
    rules:
      - alert: ErrorBudgetFastBurn
        expr: >
          sum(rate(publish_errors_total{{topic="{topic}"}}[1h]))
          / sum(rate(publish_total{{topic="{topic}"}}[1h])) > {14.4 * budget:.5f}
        labels: {{severity: page, team: "{team}"}}
      - alert: ErrorBudgetSlowBurn
        expr: >
          sum(rate(publish_errors_total{{topic="{topic}"}}[6h]))
          / sum(rate(publish_total{{topic="{topic}"}}[6h])) > {6 * budget:.5f}
        labels: {{severity: page, team: "{team}"}}
      - alert: ConsumerLagFiveMinutes
        expr: sum by (consumergroup) (kafka_consumergroup_lag{{topic="{topic}"}}) > {s["lag_alert_messages"]}
        for: 10m
        labels: {{severity: ticket, team: "{team}"}}
      - alert: UnderReplicatedPartitions
        expr: sum(kafka_topic_partition_under_replicated_partition{{topic="{topic}"}}) > 0
        for: 5m
        labels: {{severity: page, team: platform}}
''',
        "platform-request.yml": f'''name: platform request {team}
on:
  pull_request: {{paths: ["requests/{team}/**"]}}
  push: {{branches: [main], paths: ["requests/{team}/**"]}}
permissions: {{contents: read, id-token: write}}
jobs:
  terraform:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{{{ vars.PLATFORM_ROLE_ARN }}}}
          aws-region: us-east-1
      - run: terraform -chdir=requests/{team} init
      - run: terraform -chdir=requests/{team} plan -out=tf.plan
      - if: github.event_name == 'push'
        run: terraform -chdir=requests/{team} apply tf.plan
# The Kubernetes files are not applied here: Argo CD syncs them from main.
''',
        "runbook.md": f'''# On call: {topic} (owner: {team})

## ConsumerLagFiveMinutes (more than {s["lag_alert_messages"]:,} messages behind)
1. Is one partition behind or all of them? One: a stuck consumer or a hot key. All: too little throughput.
2. All behind: check pods against the limit of {q["max_pods"]}; past {q["partitions"]} consumers nothing is gained.
3. Messages are deleted {q["retention_hours"]} hours after they are written. Say how long is left.

## UnderReplicatedPartitions
1. Find the broker that left the in-sync set. Check its disk and network first.
2. Writes succeed while {q["min_insync_replicas"]} copies are in sync. Do not restart a second broker.

## Error budget
{s["budget_minutes"]} minutes in 30 days at {q["availability_slo"]:g}%.
''',
    }
