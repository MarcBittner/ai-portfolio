"""Guardrail checks over a CloudFormation template. Pure rules: a model never decides pass or fail."""

from __future__ import annotations

import json

ADMIN_PORTS = (3389, 5985, 5986, 445)


def _list(value) -> list:
    return value if isinstance(value, list) else [value]


def check(template: dict) -> list[dict]:
    found: list[dict] = []

    def add(rule: str, resource: str, problem: str, fix: str):
        found.append({"rule": rule, "resource": resource, "problem": problem, "fix": fix})

    resources = template.get("Resources")
    if not isinstance(resources, dict) or not resources:
        add("G0", "-", "no Resources section", "paste a CloudFormation JSON template")
        return found
    for name, res in resources.items():
        if not isinstance(res, dict):
            add("G0", name, "resource is not an object", "fix the template")
            continue
        kind, props = res.get("Type", ""), res.get("Properties") or {}
        if kind == "AWS::EC2::LaunchTemplate":
            data = props.get("LaunchTemplateData") or {}
            if (data.get("MetadataOptions") or {}).get("HttpTokens") != "required":
                add("G1", name, "instance metadata v1 allowed", "MetadataOptions.HttpTokens: required")
            if any(not (m.get("Ebs") or {}).get("Encrypted") for m in data.get("BlockDeviceMappings") or []):
                add("G2", name, "unencrypted EBS volume", "Encrypted: true on every mapping")
            if str(data.get("ImageId", "")).startswith("ami-"):
                add("G3", name, "AMI id hard-coded, fleet cannot be rehydrated", "resolve the golden AMI from SSM parameters")
            if data.get("KeyName"):
                add("G4", name, "key pair attached", "administer through SSM Session Manager")
        if kind == "AWS::EC2::SecurityGroup":
            for rule in props.get("SecurityGroupIngress") or []:
                low, high = int(rule.get("FromPort", 0)), int(rule.get("ToPort", 65535))
                everything = str(rule.get("IpProtocol")) == "-1"
                admin = everything or any(low <= p <= high for p in ADMIN_PORTS)
                if rule.get("CidrIp") == "0.0.0.0/0" and admin:
                    add("G5", name, f"admin port open to the internet ({low}-{high})", "no RDP, WinRM or SMB inbound")
        if kind == "AWS::IAM::Role":
            if not props.get("PermissionsBoundary"):
                add("G6", name, "role without a permissions boundary", "set PermissionsBoundary")
            for policy in props.get("Policies") or []:
                for st in _list((policy.get("PolicyDocument") or {}).get("Statement") or []):
                    actions = _list(st.get("Action") or [])
                    if st.get("Effect") == "Allow" and any(a == "*" or str(a).endswith(":*") for a in actions):
                        add("G7", name, "wildcard IAM action", "name the exact actions")
        if kind == "AWS::AutoScaling::AutoScalingGroup" and not (res.get("UpdatePolicy") or {}).get("AutoScalingRollingUpdate"):
            add("G8", name, "no rolling update policy: a new AMI never replaces running servers", "add UpdatePolicy")
    return found


def parse(text: str) -> dict:
    doc = json.loads(text)
    if not isinstance(doc, dict):
        raise ValueError("template must be a JSON object")
    return doc


HAND_BUILT = {"Resources": {
    "Launch": {"Type": "AWS::EC2::LaunchTemplate", "Properties": {"LaunchTemplateData": {
        "ImageId": "ami-0123456789abcdef0", "KeyName": "shared-admin",
        "BlockDeviceMappings": [{"DeviceName": "/dev/sda1", "Ebs": {"VolumeSize": 100}}]}}},
    "Rdp": {"Type": "AWS::EC2::SecurityGroup", "Properties": {"SecurityGroupIngress": [
        {"IpProtocol": "tcp", "FromPort": 3389, "ToPort": 3389, "CidrIp": "0.0.0.0/0"}]}},
    "Role": {"Type": "AWS::IAM::Role", "Properties": {"Policies": [{"PolicyName": "all", "PolicyDocument": {
        "Statement": [{"Effect": "Allow", "Action": "s3:*", "Resource": "*"}]}}]}},
    "Fleet": {"Type": "AWS::AutoScaling::AutoScalingGroup", "Properties": {}},
}}
