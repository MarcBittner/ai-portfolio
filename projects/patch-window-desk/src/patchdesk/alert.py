"""Scheduled Lambda: publish overdue POA&M items (infra/poam-alerts.yaml)."""
import json
import os
from datetime import date

from .rules import overdue


def message(items: list[dict], today: str) -> str:
    late = overdue(items, today)
    return "\n".join(f"{i['id']} {i['server']} {i['severity']}: {i['title']} (due {i['due']})" for i in late)


def handler(event, context, s3=None, sns=None, today: str | None = None):
    if s3 is None or sns is None:
        import boto3  # present in the Lambda runtime
        s3, sns = boto3.client("s3"), boto3.client("sns")
    body = s3.get_object(Bucket=os.environ["ITEMS_BUCKET"], Key=os.environ["ITEMS_KEY"])["Body"].read()
    text = message(json.loads(body), today or date.today().isoformat())
    if text:
        sns.publish(TopicArn=os.environ["TOPIC_ARN"], Subject="Overdue POA&M items", Message=text)
    return {"overdue": len(text.splitlines())}
