import re

SAMPLES = {
    "risky": {"title": "New tenant stream app with gaps", "text": '''resource "aws_kinesisanalyticsv2_application" "ads_team" {
  name                   = "ads-team-flink"
  runtime_environment    = "FLINK-1_18"
  service_execution_role = aws_iam_role.ads.arn
  checkpointing_enabled  = false
}
resource "aws_msk_topic" "ads_events" {
  name               = "ads.events"
  replication_factor = 1
  min_insync_replicas = 1
}
resource "aws_s3_bucket" "ads_checkpoints" {
  bucket = "stream-ads-checkpoints"
}
resource "aws_iam_policy" "ads" {
  policy = jsonencode({ Statement = [{ Action = "s3:*", Resource = "*", Effect = "Allow" }] })
}
'''},
    "clean": {"title": "New tenant stream app, complete", "text": '''resource "aws_kinesisanalyticsv2_application" "ads_team" {
  name                   = "ads-team-flink"
  runtime_environment    = "FLINK-1_18"
  service_execution_role = aws_iam_role.ads.arn
  checkpointing_enabled  = true
  tags = { tenant = "ads", cost_center = "data-platform" }
}
resource "aws_msk_topic" "ads_events" {
  name               = "ads.events"
  replication_factor = 3
  min_insync_replicas = 2
}
resource "aws_s3_bucket" "ads_checkpoints" {
  bucket = "stream-ads-checkpoints"
}
resource "aws_s3_bucket_lifecycle_configuration" "ads_checkpoints" {
  bucket = aws_s3_bucket.ads_checkpoints.id
}
resource "aws_cloudwatch_metric_alarm" "ads_checkpoint_age" {
  alarm_name  = "ads-team-flink-checkpoint-age"
  metric_name = "lastCheckpointDuration"
  dimensions  = { Application = "ads-team-flink" }
}
resource "aws_cloudwatch_metric_alarm" "ads_lag" {
  alarm_name  = "ads-team-flink-consumer-lag"
  metric_name = "millisBehindLatest"
  dimensions  = { Application = "ads-team-flink" }
}
resource "aws_iam_policy" "ads" {
  policy = jsonencode({ Statement = [{ Action = ["s3:GetObject", "s3:PutObject"], Resource = "arn:aws:s3:::stream-ads-checkpoints/*", Effect = "Allow" }] })
}
'''},
}
HEAD = re.compile(r'resource\s+"([\w-]+)"\s+"([\w-]+)"\s*\{')


def blocks(text: str) -> list[dict]:
    out = []
    for m in HEAD.finditer(text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        out.append({"type": m.group(1), "name": m.group(2), "body": text[m.end(): i - 1]})
    return out


def review(text: str) -> dict:
    bs = blocks(text)
    alls = "\n".join(b["body"] for b in bs)
    f = []

    def add(rule, sev, block, msg, fix):
        f.append({"rule": rule, "severity": sev, "resource": f'{block["type"]}.{block["name"]}', "finding": msg, "fix": fix})

    for b in bs:
        body = b["body"]
        if b["type"] == "aws_kinesisanalyticsv2_application":
            if re.search(r"checkpointing_enabled\s*=\s*false", body):
                add("checkpointing-off", "high", b, "Checkpointing is off, so a crash loses window state.", "set checkpointing_enabled = true")
            if not re.search(r"tags\s*=\s*\{[^}]*tenant", body):
                add("no-tenant-tag", "medium", b, "No tenant tag: cost and quota cannot be attributed to a team.", 'add tags = { tenant = "<team>" }')
            alarmed = re.findall(r"alarm_name\s*=\s*\"" + re.escape(re.search(r'name\s*=\s*"([^"]+)"', body).group(1) if re.search(r'name\s*=\s*"([^"]+)"', body) else "?"), text)
            if len(alarmed) < 2:
                add("missing-alarms", "medium", b, "Fewer than two alarms (checkpoint age and consumer lag) reference this application.", "add alarms on checkpoint duration and millisBehindLatest")
        if b["type"] == "aws_msk_topic":
            rf = re.search(r"replication_factor\s*=\s*(\d+)", body)
            isr = re.search(r"min_insync_replicas\s*=\s*(\d+)", body)
            if rf and int(rf.group(1)) < 3 or isr and int(isr.group(1)) < 2:
                add("topic-durability", "high", b, "Replication factor under 3 or min in-sync replicas under 2: one broker loss drops acknowledged events.", "use replication_factor = 3 and min_insync_replicas = 2")
        if b["type"] == "aws_s3_bucket" and "checkpoint" in b["name"] and not any(x["type"] == "aws_s3_bucket_lifecycle_configuration" and b["name"] in x["name"] for x in bs):
            add("checkpoint-retention", "low", b, "Checkpoint bucket has no lifecycle rule: old snapshots accumulate.", "add a lifecycle expiration")
    if re.search(r'Action\s*=\s*"[\w]*:?\*"', alls) or re.search(r'Resource\s*=\s*"\*"', alls):
        pol = next(b for b in bs if b["type"] == "aws_iam_policy" and re.search(r'Action\s*=\s*"[\w]*:?\*"|Resource\s*=\s*"\*"', b["body"]))
        add("wildcard-iam", "high", pol, "Wildcard action or resource lets one tenant's job reach every tenant's data.", "scope actions and the bucket prefix per tenant")
    order = {"high": 0, "medium": 1, "low": 2}
    f.sort(key=lambda x: (order[x["severity"]], x["rule"]))
    return {"resources": len(bs), "findings": f, "verdict": "block" if any(x["severity"] == "high" for x in f) else ("approve with comments" if f else "approve")}
