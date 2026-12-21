"""Render the infrastructure for one feed from its config: a Step Functions definition and Terraform. Nothing is applied."""

from __future__ import annotations

import json

from cfp import data


def state_machine(feed: str) -> dict:
    cfg = data.FEEDS[feed]
    retry = [{"ErrorEquals": ["States.TaskFailed"], "IntervalSeconds": 30, "MaxAttempts": 2, "BackoffRate": 2.0}]
    return {
        "Comment": f"{feed} {cfg['kind']} feed, generated from feeds config",
        "StartAt": "ValidateContract",
        "States": {
            "ValidateContract": {"Type": "Task", "Resource": "arn:aws:states:::batch:submitJob.sync", "Parameters": {"JobName": f"{feed}-contract", "JobQueue": "feeds", "JobDefinition": "contract-check"}, "Retry": retry, "Catch": [{"ErrorEquals": ["States.ALL"], "Next": "Summarize"}], "Next": "Load"},
            "Load": {"Type": "Task", "Resource": "arn:aws:states:::batch:submitJob.sync", "Parameters": {"JobName": f"{feed}-load", "JobQueue": "feeds", "JobDefinition": "load-raw"}, "Next": "Transform"},
            "Transform": {"Type": "Task", "Resource": "arn:aws:states:::batch:submitJob.sync", "Parameters": {"JobName": f"{feed}-dbt", "JobQueue": "feeds", "JobDefinition": "dbt-build"}, "Catch": [{"ErrorEquals": ["States.ALL"], "Next": "Summarize"}], "End": True},
            "Summarize": {"Type": "Task", "Resource": "arn:aws:states:::lambda:invoke", "Parameters": {"FunctionName": "summarize-failure", "Payload": {"feed": feed}}, "Next": "Failed"},
            "Failed": {"Type": "Fail"},
        },
    }


def terraform(feed: str) -> str:
    cfg = data.FEEDS[feed]
    return f'''module "feed_{feed}" {{
  source        = "./modules/carrier-feed"
  name          = "{feed}"
  kind          = "{cfg['kind']}"
  landing_path  = "s3://$${{var.lake}}/landing/{feed}/"
  schedule      = "{cfg['schedule']}"
  definition    = file("generated/{feed}.asl.json")
  bad_row_limit = {cfg['threshold']}
}}

resource "aws_cloudwatch_metric_alarm" "{feed}_volume" {{
  alarm_name          = "{feed}-volume-drop"
  metric_name         = "RowsLoaded"
  namespace           = "Feeds/{feed}"
  comparison_operator = "LessThanThreshold"
  threshold           = 0
  alarm_actions       = [var.pager_topic]
}}
'''


def render(feed: str) -> dict:
    return {"feed": feed, "state_machine": state_machine(feed), "terraform": terraform(feed), "state_machine_json": json.dumps(state_machine(feed), indent=2)}
