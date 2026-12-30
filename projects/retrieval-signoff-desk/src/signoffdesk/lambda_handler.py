"""API Gateway (REST, proxy integration) entry point for the same contract."""
import base64
import json

from .contract import handle


def lambda_handler(event, context=None):
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8", "replace")
    client = (event.get("requestContext") or {}).get("identity", {}).get("sourceIp", "unknown")
    version = (event.get("pathParameters") or {}).get("version", "v1")
    status, body = handle(event.get("headers") or {}, raw, client=client, path_version=version)
    return {"statusCode": status, "headers": {"Content-Type": "application/json"}, "body": json.dumps(body)}
