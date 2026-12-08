"""Infrastructure PR review for a Terraform diff: IAM, alarms, cost, network exposure and secrets. Rules are code; the model only orders them."""

import re

BLOCK_RE = re.compile(r'^\+\s*resource\s+"(?P<type>\w+)"\s+"(?P<name>[\w-]+)"\s*\{')
NEEDS_ALARM = {"aws_ecs_service", "aws_lambda_function", "aws_dynamodb_table", "aws_lb", "aws_sqs_queue"}
WILDCARD_OK = {"xray:PutTraceSegments", "xray:PutTelemetryRecords", "cloudwatch:PutMetricData", "logs:CreateLogGroup"}
USD_MONTH = {"nat": 33, "wcu": 0.47, "rcu": 0.09}
INSTANCE_HOURLY = {"m5.4xlarge": 0.768, "m5.8xlarge": 1.536, "r5.4xlarge": 1.008, "c5.4xlarge": 0.68, "m5.large": 0.096}
SECRET_RE = re.compile(r'(password|secret|api_key|token)\s*=\s*"(?!var\.|data\.)[^"$]{6,}"|AKIA[0-9A-Z]{16}', re.I)


def parse(diff: str) -> list[dict]:
    blocks, cur = [], None
    for i, line in enumerate(diff.splitlines(), 1):
        m = BLOCK_RE.match(line)
        if m:
            cur = {"type": m["type"], "name": m["name"], "line": i, "body": []}
            blocks.append(cur)
        elif cur is not None and line.startswith("+"):
            cur["body"].append((i, line[1:]))
        elif cur is not None and not line.strip():
            cur = None
    return blocks


def _flat(b: dict) -> str:
    return "\n".join(t for _, t in b["body"])


def _actions(text: str) -> list[str]:
    out = []
    for m in re.finditer(r'[Aa]ctions?\s*[=:]\s*\[?([^\]\n]*)', text):
        out += re.findall(r'"([\w:*]+)"', m.group(1))
    return out


def review(diff: str) -> dict:
    blocks = parse(diff)
    if not blocks:
        return {"kind": "iac", "ok": False, "error": "no added resource blocks found: paste a unified diff where new lines start with +", "findings": [], "stats": {}}
    f = []

    def add(rid, sev, b, text, usd=None):
        f.append({"id": rid, "severity": sev, "resource": f"{b['type']}.{b['name']}", "line": b["line"], "text": text, **({"usd_month": usd} if usd is not None else {})})

    alarm_text = "\n".join(_flat(b) for b in blocks if b["type"] == "aws_cloudwatch_metric_alarm")
    for b in blocks:
        t = _flat(b)
        if b["type"] in ("aws_iam_policy", "aws_iam_role_policy", "aws_iam_policy_document"):
            for st in re.findall(r"\{[^{}]*[Aa]ction[^{}]*\}", t):
                acts = _actions(st)
                star_res = bool(re.search(r'[Rr]esources?\s*[=:]\s*\[?\s*"\*"', st))
                if "*" in acts or any(a.endswith(":*") for a in acts):
                    add("IAM-WILDCARD-ACTION", "high" if "*" in acts else "medium", b, "action wildcard " + ", ".join(a for a in acts if a.endswith("*")) + ": list the calls the service needs")
                risky = [a for a in acts if a not in WILDCARD_OK]
                if star_res and risky:
                    add("IAM-WILDCARD-RESOURCE", "high", b, "Resource is * for " + ", ".join(risky[:4]) + ": scope it to the ARNs of this service")
        if b["type"] in NEEDS_ALARM and f"{b['type']}.{b['name']}" not in alarm_text and b["name"] not in alarm_text:
            add("ALARM-MISSING", "medium", b, f"new {b['type']} has no CloudWatch alarm in this change: add error and saturation alarms with a runbook link")
        if b["type"] == "aws_nat_gateway":
            add("COST-NAT", "medium", b, f"a NAT gateway costs about {USD_MONTH['nat']} USD a month before data charges (assumed list price); "
                "consider VPC endpoints for S3 and DynamoDB", USD_MONTH["nat"])
        if b["type"] == "aws_dynamodb_table" and "PROVISIONED" in t:
            w = re.search(r"write_capacity\s*=\s*(\d+)", t)
            r = re.search(r"read_capacity\s*=\s*(\d+)", t)
            usd = round((int(w[1]) if w else 0) * USD_MONTH["wcu"] + (int(r[1]) if r else 0) * USD_MONTH["rcu"])
            if usd >= 200 and "aws_appautoscaling_target" not in diff:
                add("COST-PROVISIONED", "medium", b, f"fixed capacity of about {usd} USD a month with no autoscaling; use on-demand or add an autoscaling target", usd)
        it = re.search(r'instance_type\s*=\s*"([\w.]+)"', t)
        if it and INSTANCE_HOURLY.get(it[1], 0) >= 0.6:
            n = re.search(r"(?:desired_capacity|count|min_size)\s*=\s*(\d+)", t)
            usd = round(INSTANCE_HOURLY[it[1]] * 730 * (int(n[1]) if n else 1))
            add("COST-INSTANCE", "medium", b, f"{it[1]} x {n[1] if n else 1} is about {usd} USD a month (assumed list price): confirm the sizing against measured load", usd)
        if b["type"] in ("aws_security_group", "aws_security_group_rule") and re.search(r'cidr_blocks\s*=\s*\[\s*"0\.0\.0\.0/0"', t):
            ports = {int(p) for p in re.findall(r"(?:from_port|to_port)\s*=\s*(\d+)", t)}
            if ports - {80, 443}:
                add("NET-OPEN-INGRESS", "high", b, "ports " + ", ".join(map(str, sorted(ports - {80, 443}))) + " are open to the whole internet")
        if SECRET_RE.search(t):
            add("SECRET-IN-CODE", "high", b, "a credential is written into the file: use Secrets Manager or SSM and pass a reference")
    order = {"high": 0, "medium": 1, "low": 2}
    f.sort(key=lambda x: (order[x["severity"]], x["line"]))
    verdict = "request changes" if any(x["severity"] == "high" for x in f) else ("approve with comments" if f else "approve")
    return {"kind": "iac", "ok": True, "stats": {"resources": len(blocks), "findings": len(f), "usd_month": sum(x.get("usd_month", 0) for x in f)}, "findings": f, "verdict": verdict}


SAMPLES = {
    "risky-service": {"title": "New ECS service and its role", "expect": ["ALARM-MISSING", "IAM-WILDCARD-ACTION", "IAM-WILDCARD-RESOURCE", "NET-OPEN-INGRESS", "SECRET-IN-CODE"],
                     "text": '''+resource "aws_ecs_service" "dealer_feed" {
+  name          = "dealer-feed"
+  desired_count = 4
+}
+
+resource "aws_iam_role_policy" "dealer_feed" {
+  name   = "dealer-feed"
+  policy = jsonencode({
+    Statement = [{ Effect = "Allow", Action = ["dynamodb:*", "s3:GetObject"], Resource = "*" }]
+  })
+}
+
+resource "aws_security_group_rule" "debug" {
+  type        = "ingress"
+  from_port   = 22
+  to_port     = 22
+  cidr_blocks = ["0.0.0.0/0"]
+}
+
+resource "aws_db_instance" "feed" {
+  password = "hunter2hunter2"
+}
'''},
    "cost-surprise": {"title": "A data tier that looks routine", "expect": ["COST-INSTANCE", "COST-NAT", "COST-PROVISIONED"], "text": '''+resource "aws_nat_gateway" "per_az" {
+  allocation_id = aws_eip.nat.id
+}
+
+resource "aws_dynamodb_table" "tenant_events" {
+  billing_mode   = "PROVISIONED"
+  read_capacity  = 2000
+  write_capacity = 1500
+}
+
+resource "aws_cloudwatch_metric_alarm" "events_throttle" {
+  alarm_name = "tenant-events-throttle"
+  dimensions = { TableName = aws_dynamodb_table.tenant_events.name }
+}
+
+resource "aws_autoscaling_group" "java_api" {
+  instance_type    = "m5.4xlarge"
+  desired_capacity = 6
+}
'''},
    "clean": {"title": "Scoped role with its alarm", "expect": [], "text": '''+resource "aws_lambda_function" "inventory_sync" {
+  function_name = "inventory-sync"
+}
+
+resource "aws_cloudwatch_metric_alarm" "inventory_sync_errors" {
+  alarm_name = "inventory-sync-errors"
+  dimensions = { FunctionName = aws_lambda_function.inventory_sync.function_name }
+}
+
+resource "aws_iam_role_policy" "inventory_sync" {
+  name   = "inventory-sync"
+  policy = jsonencode({
+    Statement = [
+      { Effect = "Allow", Action = ["dynamodb:GetItem", "dynamodb:PutItem"], Resource = "arn:aws:dynamodb:us-east-1:111122223333:table/tenant-config" },
+      { Effect = "Allow", Action = ["xray:PutTraceSegments"], Resource = "*" }
+    ]
+  })
+}
'''},
}
