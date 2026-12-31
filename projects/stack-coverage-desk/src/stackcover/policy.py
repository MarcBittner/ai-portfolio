"""Reads a cloud IAM policy as data. It is a first pass, not a policy simulator."""
import json

ADMIN = ("iam:", "sts:assumerole", "kms:", "organizations:")
READ = ("get", "list", "describe")

SAMPLE = json.dumps({"Version": "2012-10-17", "Statement": [
    {"Sid": "Deploy", "Effect": "Allow", "Action": ["s3:*", "iam:PassRole"], "Resource": "*"},
    {"Sid": "Support", "Effect": "Allow", "Action": "kms:Decrypt", "Resource": "arn:aws:kms:us-east-1:111111111111:key/example"},
    {"Sid": "Logs", "Effect": "Allow", "Action": ["logs:DescribeLogGroups"], "Resource": "*"}]}, indent=2)


def _list(value):
    return value if isinstance(value, list) else [] if value is None else [value]


def review(text):
    try:
        doc = json.loads(text)
        statements = _list(doc["Statement"])
        if not statements or not all(isinstance(s, dict) and s.get("Effect") in ("Allow", "Deny") for s in statements):
            raise KeyError
    except (ValueError, KeyError, TypeError, RecursionError):
        return {"error": "policy: not a JSON policy with a Statement list, each with Effect Allow or Deny", "findings": []}
    findings = []
    for n, s in enumerate(statements, 1):
        if s["Effect"] != "Allow":
            continue
        name = str(s.get("Sid") or f"statement {n}")[:60]
        actions = [str(a).lower() for a in _list(s.get("Action"))]
        wide = "*" in _list(s.get("Resource"))
        condition = json.dumps(s.get("Condition", {})).lower()

        def add(level, problem, fix, name=name):
            findings.append({"statement": name, "level": level, "problem": problem, "fix": fix})

        if "NotAction" in s:
            add("high", "Allows everything except a list, so every new cloud service is allowed too.", "Name the actions that are needed.")
        if "*" in actions:
            add("high", "Allows every action.", "Name the actions that are needed.")
        for a in actions:
            if a.endswith(":*"):
                add("high" if wide else "medium", f"Allows everything in {a[:-2][:40]}.", "List the actions the job really calls.")
        if "iam:passrole" in actions and wide:
            add("high", "Can hand any role to a service, which is a route to admin.", "Limit Resource to the role names, and set iam:PassedToService.")
        if wide and any(":" in a and not a.endswith(":*") and a != "iam:passrole" and not a.split(":")[1].startswith(READ) for a in actions):
            add("medium", "Changes are allowed on every resource.", "Name the resources by ARN.")
        if any(a.startswith(ADMIN) for a in actions) and "multifactorauthpresent" not in condition:
            add("medium", "Touches identity or keys without requiring MFA.", "For people, require aws:MultiFactorAuthPresent. For services, restrict the source.")
        if s.get("Principal") in ("*", {"AWS": "*"}) and not s.get("Condition"):
            add("high", "Anyone on the internet can use this.", "Name the accounts or roles allowed.")
    findings.sort(key=lambda f: f["level"] != "high")
    return {"error": None, "findings": findings}
