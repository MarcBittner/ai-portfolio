"""Rules over a CloudFormation template. Control numbers are NIST SP 800-171 Rev. 2."""

import json
import re

CONTROLS = {
    "3.1.5": "Least privilege",
    "3.3.1": "Create and keep audit logs",
    "3.8.9": "Protect backups",
    "3.13.1": "Watch and control network boundaries",
    "3.13.8": "Encrypt data in transit",
    "3.13.11": "FIPS-validated cryptography",
    "3.13.16": "Protect data at rest",
    "3.14.6": "Monitor for attacks",
}

# fix name -> (kind, title, why it matters, the CDK change)
FIXES = {
    "partition_arn": ("govcloud", "ARN is written for the commercial partition",
                      "GovCloud ARNs start with arn:aws-us-gov. A literal arn:aws: matches nothing there.",
                      'self.format_arn(service="ssm", resource="parameter", resource_name="ingest/*")'),
    "region": ("govcloud", "Image address points at a commercial region",
               "GovCloud accounts cannot use a registry pinned to us-east-1.",
               'f"{self.account}.dkr.ecr.{self.region}.{self.url_suffix}"'),
    "no_cloudfront": ("govcloud", "CloudFront is not offered inside GovCloud",
                      "The stack would fail to create. Serve the dashboard from the load balancer.",
                      "# remove cloudfront.CfnDistribution"),
    "bucket": ("control", "Telemetry bucket has no managed key, TLS rule or public access block",
               "Test data would rest and move without the protections an assessor asks for.",
               "encryption=KMS_MANAGED, enforce_ssl=True, block_public_access=BLOCK_ALL"),
    "database": ("control", "Database is unencrypted, single zone, one day of backups",
                 "One zone outage stops test reporting, and the backups are unprotected.",
                 "storage_encrypted=True, multi_az=True, backup_retention=Duration.days(30)"),
    "least_privilege": ("control", "Ingest role can do anything to every bucket",
                        "s3:* on * lets one compromised host read or delete all data.",
                        'actions=["s3:PutObject","s3:GetObject"], resources=[data.arn_for_objects("*")]'),
    "tls": ("control", "Dashboard is served over plain HTTP",
            "Traffic is readable on the way. A FIPS TLS policy also covers the cryptography control.",
            "port=443, certificates=[...], ssl_policy=SslPolicy.FIPS_TLS13_12"),
    "eks_private": ("control", "Cluster API is open to the internet",
                    "The Kubernetes control endpoint should only be reachable from inside the network.",
                    "endpoint_public_access=False"),
    "flow_logs": ("control", "Network has no flow logs",
                  "Nobody can show what talked to what.",
                  'vpc.add_flow_log("FlowLog")'),
    "audit_trail": ("control", "No CloudTrail trail",
                    "API activity is not kept as audit evidence.",
                    "cloudtrail.Trail(..., is_multi_region_trail=True, enable_file_validation=True)"),
    "guardduty": ("control", "GuardDuty is not switched on",
                  "Nothing watches the account for attack behaviour.",
                  "guardduty.CfnDetector(enable=True)"),
    "s3_endpoint": ("cost", "S3 traffic goes through the NAT gateways",
                    "You pay per GB for traffic that can stay on the AWS network for free.",
                    'vpc.add_gateway_endpoint("S3", service=GatewayVpcEndpointAwsService.S3)'),
    "gp3": ("cost", "Build cache disk is gp2",
            "gp3 costs less per GB for the same job.",
            'volume_type="gp3"'),
}

# Sample monthly prices, rounded and invented for the demo. Not a quote.
NAT_GATEWAY, NAT_GB, S3_GB_THROUGH_NAT = 40, 0.055, 6000
GB_MONTH = {"gp2": 0.12, "gp3": 0.096}
DB_ZONE, DB_STORAGE_GB, ALB, EKS, DETECTOR, TRAIL, FLOW = 180, 0.138, 22, 73, 30, 8, 25


def _of(template: dict, kind: str) -> list[tuple[str, dict]]:
    return [(k, r.get("Properties") or {}) for k, r in template.get("Resources", {}).items() if r.get("Type") == kind]


def _statements(template):
    for kind in ("AWS::IAM::Policy", "AWS::IAM::ManagedPolicy"):
        for name, props in _of(template, kind):
            for statement in (props.get("PolicyDocument") or {}).get("Statement", []):
                yield name, statement


def _list(value):
    return value if isinstance(value, list) else [value]


def _hits(template: dict) -> dict[str, list[str]]:
    hits: dict[str, list[str]] = {name: [] for name in FIXES}
    for name, resource in template.get("Resources", {}).items():
        text = json.dumps(resource)
        if re.search(r"arn:aws:(?!iam::aws:)", text):
            hits["partition_arn"].append(name)
        if re.search(r"\b(us|eu|ap)-(east|west|central|south|southeast|northeast)-\d(?!\d)", text) and "us-gov-" not in text:
            hits["region"].append(name)
    hits["no_cloudfront"] = [n for n, _ in _of(template, "AWS::CloudFront::Distribution")]
    for name, p in _of(template, "AWS::S3::Bucket"):
        if not p.get("BucketEncryption") or not p.get("PublicAccessBlockConfiguration"):
            hits["bucket"].append(name)
    for name, p in _of(template, "AWS::RDS::DBInstance"):
        if not (p.get("StorageEncrypted") and p.get("MultiAZ") and int(p.get("BackupRetentionPeriod", 1)) >= 7):
            hits["database"].append(name)
    for name, s in _statements(template):
        if s.get("Effect") == "Allow" and "*" in _list(s.get("Resource")) and any(
            a == "*" or a.endswith(":*") for a in _list(s.get("Action"))
        ):
            hits["least_privilege"].append(name)
    for name, p in _of(template, "AWS::ElasticLoadBalancingV2::Listener"):
        if p.get("Protocol") != "HTTPS" or "FIPS" not in p.get("SslPolicy", ""):
            hits["tls"].append(name)
    for name, p in _of(template, "AWS::EKS::Cluster"):
        if (p.get("ResourcesVpcConfig") or {}).get("EndpointPublicAccess", True):
            hits["eks_private"].append(name)
    vpcs = [n for n, _ in _of(template, "AWS::EC2::VPC")]
    if vpcs and not _of(template, "AWS::EC2::FlowLog"):
        hits["flow_logs"] = vpcs
    if not _of(template, "AWS::CloudTrail::Trail"):
        hits["audit_trail"] = ["(whole stack)"]
    if not _of(template, "AWS::GuardDuty::Detector"):
        hits["guardduty"] = ["(whole stack)"]
    s3_endpoint = any("s3" in json.dumps(p.get("ServiceName", "")) for _, p in _of(template, "AWS::EC2::VPCEndpoint"))
    if _of(template, "AWS::EC2::NatGateway") and not s3_endpoint:
        hits["s3_endpoint"] = [n for n, _ in _of(template, "AWS::EC2::NatGateway")]
    hits["gp3"] = [n for n, p in _of(template, "AWS::EC2::Volume") if p.get("VolumeType", "gp2") == "gp2"]
    return hits


CONTROL_OF = {
    "bucket": ["3.13.16", "3.13.8"], "database": ["3.13.16", "3.8.9"], "least_privilege": ["3.1.5"],
    "tls": ["3.13.8", "3.13.11"], "eks_private": ["3.13.1"], "flow_logs": ["3.13.1", "3.3.1"],
    "audit_trail": ["3.3.1"], "guardduty": ["3.14.6"],
}


def cost(template: dict) -> list[dict]:
    hits = _hits(template)
    rows = []

    def add(item, dollars):
        if dollars:
            rows.append({"item": item, "monthly": round(dollars)})

    nats = len(_of(template, "AWS::EC2::NatGateway"))
    add(f"NAT gateways ({nats})", nats * NAT_GATEWAY)
    add("S3 data through NAT", S3_GB_THROUGH_NAT * NAT_GB if hits["s3_endpoint"] else 0)
    for _, p in _of(template, "AWS::RDS::DBInstance"):
        zones = 2 if p.get("MultiAZ") else 1
        add(f"Database ({zones} zone{'s' if zones > 1 else ''})",
            zones * (DB_ZONE + int(p.get("AllocatedStorage", 20)) * DB_STORAGE_GB))
    for _, p in _of(template, "AWS::EC2::Volume"):
        kind = p.get("VolumeType", "gp2")
        add(f"Build cache disk ({kind})", int(p.get("Size", 0)) * GB_MONTH.get(kind, GB_MONTH["gp2"]))
    add("Kubernetes control plane", len(_of(template, "AWS::EKS::Cluster")) * EKS)
    add("Load balancer", len(_of(template, "AWS::ElasticLoadBalancingV2::LoadBalancer")) * ALB)
    add("GuardDuty", len(_of(template, "AWS::GuardDuty::Detector")) * DETECTOR)
    add("CloudTrail storage", len(_of(template, "AWS::CloudTrail::Trail")) * TRAIL)
    add("Flow logs", len(_of(template, "AWS::EC2::FlowLog")) * FLOW)
    return rows


def review(template: dict) -> dict:
    hits = _hits(template)
    findings = [
        {"id": name, "kind": FIXES[name][0], "title": FIXES[name][1], "why": FIXES[name][2],
         "change": FIXES[name][3], "resources": found, "controls": CONTROL_OF.get(name, [])}
        for name, found in hits.items() if found
    ]
    open_controls = {c for f in findings for c in f["controls"]}
    rows = cost(template)
    counts = {k: sum(f["kind"] == k for f in findings) for k in ("govcloud", "control", "cost")}
    return {
        "passes": counts["govcloud"] == 0 and counts["control"] == 0,
        "counts": counts,
        "findings": findings,
        "controls": [{"id": c, "title": t, "met": c not in open_controls} for c, t in CONTROLS.items()],
        "cost": rows,
        "monthly": sum(r["monthly"] for r in rows),
        "resources": len(template.get("Resources", {})),
    }
