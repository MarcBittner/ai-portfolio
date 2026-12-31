"""Findings on a template, and the repairs that can be made without a decision by a person."""

import copy

from . import monitoring
from .model import items, props, resources

OPEN = ("0.0.0.0/0", "::/0")
ADMIN_PORTS = {22: "SSH", 3389: "RDP", 1433: "SQL Server", 3306: "MySQL", 5432: "PostgreSQL", 6379: "Redis"}
BLOCKS = ("BlockPublicAcls", "BlockPublicPolicy", "IgnorePublicAcls", "RestrictPublicBuckets")


def yes(value):
    return value is True or value == "true"


def number(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def open_admin_ports(rule):
    if not isinstance(rule, dict) or not (rule.get("CidrIp") in OPEN or rule.get("CidrIpv6") in OPEN):
        return []
    if str(rule.get("IpProtocol")) == "-1":
        return list(ADMIN_PORTS)
    low, high = number(rule.get("FromPort"), 0), number(rule.get("ToPort"), 65535)
    return [p for p in ADMIN_PORTS if low <= p <= high]


def wildcard_statements(resource):
    policies = [props(resource).get("PolicyDocument")]
    policies += [p.get("PolicyDocument") for p in items(props(resource).get("Policies")) if isinstance(p, dict)]
    for document in policies:
        if not isinstance(document, dict):
            continue
        statements = document.get("Statement")
        for s in statements if isinstance(statements, list) else [statements]:
            if isinstance(s, dict) and s.get("Effect") == "Allow":
                actions = s.get("Action") if isinstance(s.get("Action"), list) else [s.get("Action")]
                if any(isinstance(a, str) and (a == "*" or a.endswith(":*")) for a in actions):
                    yield ", ".join(str(a) for a in actions)


def literal_password(resource):
    value = props(resource).get("MasterUserPassword")
    return isinstance(value, str) and not value.startswith("{{resolve:")


def check(template):
    found = []

    def add(severity, area, name, problem, fix, automatic=True):
        found.append({"severity": severity, "area": area, "resource": name, "problem": problem,
                      "fix": fix, "automatic": automatic})

    for name, r in resources(template).items():
        kind, p = r["Type"], props(r)
        if kind == "AWS::EC2::SecurityGroup":
            for rule in items(p.get("SecurityGroupIngress")):
                ports = open_admin_ports(rule)
                if ports:
                    add("blocker", "Network", name,
                        "Open to the whole internet: " + ", ".join(f"{ADMIN_PORTS[n]} ({n})" for n in ports),
                        "Remove the rule. Reach hosts through Session Manager, databases from the app group.")
        elif kind == "AWS::RDS::DBInstance":
            if yes(p.get("PubliclyAccessible")):
                add("blocker", "Network", name, "Database has a public address", "Turn public access off.")
            if not yes(p.get("StorageEncrypted")):
                add("blocker", "Encryption", name, "Database storage is not encrypted",
                    "Encrypt storage. An existing database is moved by restoring an encrypted snapshot copy.")
            if literal_password(r):
                add("blocker", "Identity", name, "Database password is written in the template",
                    "Generate it in Secrets Manager and read it from there.")
            if not yes(p.get("MultiAZ")):
                add("warning", "Availability", name, "Database runs in one Availability Zone", "Turn on Multi-AZ.")
            if number(p.get("BackupRetentionPeriod"), 1) == 0:
                add("blocker", "Recovery", name, "Automated backups are off", "Keep 7 days of backups.")
        elif kind == "AWS::S3::Bucket":
            block = p.get("PublicAccessBlockConfiguration")
            if not (isinstance(block, dict) and all(yes(block.get(k)) for k in BLOCKS)):
                add("blocker", "Network", name, "Bucket does not block public access", "Set all four blocks.")
            if not p.get("BucketEncryption"):
                add("warning", "Encryption", name, "Bucket encryption is not declared", "Declare SSE-KMS.")
        elif kind in ("AWS::IAM::Role", "AWS::IAM::Policy", "AWS::IAM::ManagedPolicy"):
            for actions in wildcard_statements(r):
                add("blocker", "Identity", name, f"Allows every action of a service: {actions}",
                    "List the actions the workload calls. Read them from CloudTrail or Access Analyzer.", False)
        elif kind == "AWS::ECS::Service" and number(p.get("DesiredCount"), 1) < 2:
            add("warning", "Availability", name, "One running task", "Run at least two, in two zones.")
        elif kind == "AWS::EC2::Instance":
            add("warning", "Availability", name, "A single server: nothing replaces it when it fails",
                "Move it to an Auto Scaling group or a container service. That changes how it is deployed.", False)
    for name in monitoring.unwatched(template):
        add("warning", "Monitoring", name, "No CloudWatch alarm watches it", "Add alarms, a topic and a dashboard.")
    for name in monitoring.functions_without_retention(template):
        add("warning", "Logging", name, "Function logs are kept for ever", "Declare a log group with retention.")
    found.sort(key=lambda f: (f["severity"] != "blocker", f["area"], f["resource"]))
    return found


def verdict(findings):
    if any(f["severity"] == "blocker" for f in findings):
        return "blocked"
    return "warnings" if findings else "ready"


def report(template):
    findings = check(template)
    return {"verdict": verdict(findings), "findings": findings, "resources": len(resources(template)),
            "blockers": sum(f["severity"] == "blocker" for f in findings),
            "warnings": sum(f["severity"] == "warning" for f in findings)}


def repair(template):
    """Returns (repaired template with monitoring, one line per change)."""
    out = copy.deepcopy(template)
    changes = []
    secrets = {}
    for name, r in resources(out).items():
        kind, p = r["Type"], props(r)
        r["Properties"] = p
        if kind == "AWS::EC2::SecurityGroup":
            rules = items(p.get("SecurityGroupIngress"))
            kept = [x for x in rules if not open_admin_ports(x)]
            if len(kept) != len(rules):
                p["SecurityGroupIngress"] = kept
                changes.append(f"{name}: removed {len(rules) - len(kept)} rule(s) open to the internet")
        elif kind == "AWS::RDS::DBInstance":
            for key, value, bad, text in (
                ("PubliclyAccessible", False, yes(p.get("PubliclyAccessible")), "public access off"),
                ("StorageEncrypted", True, not yes(p.get("StorageEncrypted")), "storage encrypted"),
                ("MultiAZ", True, not yes(p.get("MultiAZ")), "Multi-AZ on"),
                ("BackupRetentionPeriod", 7, number(p.get("BackupRetentionPeriod"), 1) == 0, "7 days of backups"),
            ):
                if bad:
                    p[key] = value
                    changes.append(f"{name}: {text}")
            if literal_password(r):
                secret = f"{name}Secret"
                secrets[secret] = {"Type": "AWS::SecretsManager::Secret", "Properties": {"GenerateSecretString": {
                    "SecretStringTemplate": '{"username": "dbadmin"}', "GenerateStringKey": "password",
                    "PasswordLength": 32, "ExcludeCharacters": "\"@/\\"}}}
                p["MasterUserPassword"] = {
                    "Fn::Sub": "{{resolve:secretsmanager:${" + secret + "}:SecretString:password}}"}
                changes.append(f"{name}: password now generated in Secrets Manager")
        elif kind == "AWS::S3::Bucket":
            block = p.get("PublicAccessBlockConfiguration")
            if not (isinstance(block, dict) and all(yes(block.get(k)) for k in BLOCKS)):
                p["PublicAccessBlockConfiguration"] = {k: True for k in BLOCKS}
                changes.append(f"{name}: public access blocked")
            if not p.get("BucketEncryption"):
                p["BucketEncryption"] = {"ServerSideEncryptionConfiguration": [
                    {"ServerSideEncryptionByDefault": {"SSEAlgorithm": "aws:kms"}}]}
                changes.append(f"{name}: SSE-KMS declared")
        elif kind == "AWS::ECS::Service" and number(p.get("DesiredCount"), 1) < 2:
            p["DesiredCount"] = 2
            changes.append(f"{name}: two tasks")
    out["Resources"].update(secrets)
    out, added = monitoring.add_monitoring(out)
    if added:
        changes.append(f"Monitoring: added {len(added)} resources (topic, alarms, log groups, dashboard)")
    return out, changes
