"""First-pass review of an IAM policy, and the least-privilege starting policies for each component."""
import json

ARN = "arn:aws"
REGION_ACCOUNT = "us-east-1:111122223333"
NO_RESOURCE_LEVEL = {"cloudwatch:PutMetricData", "xray:PutTraceSegments", "xray:PutTelemetryRecords"}


def _statement(sid, actions, resources, condition=None):
    s = {"Sid": sid, "Effect": "Allow", "Action": actions, "Resource": resources}
    return {**s, "Condition": condition} if condition else s


KB = f"{ARN}:bedrock:{REGION_ACCOUNT}:knowledge-base/EXAMPLEKB"
KEY = f"{ARN}:kms:{REGION_ACCOUNT}:key/example-key-id"
MODEL = f"{ARN}:bedrock:us-east-1::foundation-model/amazon.titan-embed-text-v2:0"
COMPONENTS = {
    "Retrieval Lambda": [
        _statement("QueryKnowledgeBase", ["bedrock:Retrieve"], [KB]),
        _statement("WriteOwnLogs", ["logs:CreateLogStream", "logs:PutLogEvents"],
                   [f"{ARN}:logs:{REGION_ACCOUNT}:log-group:/aws/lambda/retrieval-api:*"]),
    ],
    "Knowledge base service role": [
        _statement("ReadLandingZone", ["s3:GetObject", "s3:ListBucket"],
                   [f"{ARN}:s3:::example-landing", f"{ARN}:s3:::example-landing/*"]),
        _statement("EmbedChunks", ["bedrock:InvokeModel"], [MODEL]),
        _statement("WriteVectors", ["aoss:APIAccessAll"], [f"{ARN}:aoss:{REGION_ACCOUNT}:collection/example"]),
        _statement("DecryptContent", ["kms:Decrypt"], [KEY]),
    ],
    "Connector sync Lambda": [
        _statement("ReadEntraSecret", ["secretsmanager:GetSecretValue"],
                   [f"{ARN}:secretsmanager:{REGION_ACCOUNT}:secret:entra-app-??????"]),
        _statement("WriteLandingZone", ["s3:PutObject"], [f"{ARN}:s3:::example-landing/*"]),
        _statement("EncryptContent", ["kms:GenerateDataKey"], [KEY]),
    ],
}

SAMPLE = {
    "Version": "2012-10-17",
    "Statement": [
        {"Sid": "Everything", "Effect": "Allow", "Action": "bedrock:*", "Resource": "*"},
        {"Sid": "Files", "Effect": "Allow", "Action": ["s3:GetObject"], "Resource": "*"},
        {"Sid": "Pass", "Effect": "Allow", "Action": "iam:PassRole", "Resource": "*"},
    ],
}


def least_privilege(component):
    return {"Version": "2012-10-17", "Statement": COMPONENTS[component]}


def _list(x):
    return x if isinstance(x, list) else [x]


def review(text):
    try:
        policy = json.loads(text)
        statements = _list(policy["Statement"])
        assert statements and all(isinstance(s, dict) for s in statements)
    except (ValueError, KeyError, TypeError, AssertionError, RecursionError):
        raise ValueError("Paste a JSON policy with a Statement list.") from None
    findings = []
    for n, s in enumerate(statements):
        if s.get("Effect") != "Allow":
            continue
        sid = str(s.get("Sid") or f"statement {n + 1}")

        def add(severity, message, sid=sid):
            findings.append({"statement": sid, "severity": severity, "message": message})

        actions = [str(a) for a in _list(s.get("Action", []))]
        resources = [str(r) for r in _list(s.get("Resource", []))]
        for key in ("NotAction", "NotResource", "NotPrincipal"):
            if key in s:
                add("high", f"Allow with {key} grants everything that is not listed.")
        for a in actions:
            if "*" in a:
                add("high", f"Wildcard action {a}. Name each action.")
        if any(r in ("*", f"{ARN}:*") for r in resources) and not set(actions) <= NO_RESOURCE_LEVEL:
            add("high", "Resource is *. Name the ARNs.")
        principal = s.get("Principal")
        if principal == "*" or (isinstance(principal, dict) and "*" in _list(principal.get("AWS", []))):
            add("high", "Anyone is a principal.")
        if any(a.lower() in ("iam:passrole", "iam:*", "*") for a in actions) and "Condition" not in s:
            add("high", "Role passing without an iam:PassedToService condition.")
    high = sum(f["severity"] == "high" for f in findings)
    return {"statements": len(statements), "findings": findings, "verdict": "send back" if high else "no finding by these rules"}
