"""An invented organization, 45 days of invented CloudTrail records, and a draft policy with real mistakes."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any

P = "aws-us-gov"
ORG = "o-samplegov01"
MANAGEMENT, ARCHIVE, NETWORK = "100000000001", "100000000010", "100000000020"
RECORDS, CASEWORK = "100000000101", "100000000102"
STAGING, SANDBOX = "100000000201", "100000000301"
AWS_TOOLS, STRANGER = "777700000001", "888800000002"
OFFICE, THIEF, CONTRACTOR, HOTEL = "198.51.100.24", "203.0.113.77", "192.0.2.44", "203.0.113.150"
END = datetime(2026, 11, 30, 18, tzinfo=UTC)
DAYS = 45


def _role(account: str, name: str) -> str:
    return f"arn:{P}:iam::{account}:role/{name}"


TRAINING = _role(RECORDS, "records-training")
REPORTING = _role(RECORDS, "reporting-query")
HOST = _role(RECORDS, "records-host")
BACKUP = _role(RECORDS, "service-role/backup-copy")
RESTORE = _role(RECORDS, "restore-test")
EXPORT = f"arn:{P}:iam::{RECORDS}:user/svc-data-export"
INFERENCE = _role(CASEWORK, "casework-inference")
APP = _role(CASEWORK, "casework-app")
OLD = _role(CASEWORK, "retired-extract")
ANALYST = _role(RECORDS, "aws-reserved/sso.amazonaws.com/us-gov-west-1/AWSReservedSSO_RecordsAnalyst_0f1e2d3c4b5a6978")
BREAK_GLASS = _role(CASEWORK, "break-glass-admin")
STAGING_TRAINING = _role(STAGING, "records-training")
NOTEBOOK = _role(SANDBOX, "notebook")


def _record(
    when: datetime,
    caller: str,
    event: str,
    *,
    bucket: str | None = None,
    key: str = "part-0001.parquet",
    owner: str | None = None,
    resource: str | None = None,
    ip: str | None = None,
    endpoint: str | None = None,
    service: str | None = None,
    session: str = "",
    region: str = "us-gov-west-1",
    error: str | None = None,
) -> dict[str, Any]:
    source, name = event.split(":")
    account = caller.split(":")[4]
    is_user = ":user/" in caller
    prefix = "AKIA" if is_user else "ASIA"
    identity: dict[str, Any] = {
        "type": "IAMUser" if is_user else "AssumedRole",
        "accountId": account,
        "arn": caller
        if is_user
        else f"arn:{P}:sts::{account}:assumed-role/{caller.rsplit('/', 1)[-1]}/session",
        "accessKeyId": prefix + uuid.uuid5(uuid.NAMESPACE_OID, caller + session).hex[:16].upper(),
    }
    if not is_user:
        identity["sessionContext"] = {
            "sessionIssuer": {"type": "Role", "arn": caller, "accountId": account},
            "attributes": {"mfaAuthenticated": "false"},
        }
    if service:
        identity["invokedBy"] = service
    record: dict[str, Any] = {
        "eventVersion": "1.11",
        "eventID": str(uuid.uuid5(uuid.NAMESPACE_OID, f"{when}{caller}{event}{bucket}{key}{resource}")),
        "eventTime": when.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "eventSource": f"{source}.amazonaws.com",
        "eventName": name,
        "awsRegion": region,
        "sourceIPAddress": service or ip or "10.20.4.18",
        "userIdentity": identity,
        "recipientAccountId": account,
    }
    if endpoint:
        record["vpcEndpointId"] = endpoint
    if bucket:
        arn = f"arn:{P}:s3:::{bucket}"
        record["requestParameters"] = {"bucketName": bucket}
        record["resources"] = [{"type": "AWS::S3::Bucket", "ARN": arn, "accountId": owner or account}]
        if name not in ("ListObjectsV2",):
            record["requestParameters"]["key"] = key
            record["resources"].insert(0, {"type": "AWS::S3::Object", "ARN": f"{arn}/{key}"})
    if resource:
        record["resources"] = [{"ARN": resource, "accountId": owner or account}]
    if error:
        record["errorCode"] = error
    return record


KEY = f"arn:{P}:kms:us-gov-west-1:{RECORDS}:key/records-cui"
MODEL = f"arn:{P}:bedrock:us-gov-west-1::foundation-model/text-large"
WEST = {"s3": "vpce-0west-s3", "athena": "vpce-0west-athena", "bedrock": "vpce-0west-bedrock"}


def _athena_read(when: datetime, session: str, **origin: Any) -> list[dict[str, Any]]:
    via = {"service": "athena.amazonaws.com", "session": session}
    return [
        _record(when, REPORTING, "athena:StartQueryExecution", session=session, **origin),
        _record(when + timedelta(seconds=4), REPORTING, "s3:GetObject", bucket="records-cui", **via),
        _record(when + timedelta(seconds=5), REPORTING, "kms:Decrypt", resource=KEY, **via),
        _record(when + timedelta(seconds=40), REPORTING, "athena:GetQueryResults", session=session, **origin),
    ]


@lru_cache(maxsize=1)
def records_text() -> str:
    out: list[dict[str, Any]] = []
    add = out.append
    for d in range(DAYS):
        day = (END - timedelta(days=DAYS - 1 - d)).replace(hour=0)
        s = f"d{d}"

        def at(hour: int, minute: int = 0, day: datetime = day) -> datetime:
            return day + timedelta(hours=hour, minutes=minute)

        for n in range(3):
            part = f"train/part-{n}.parquet"
            add(_record(at(2, n), TRAINING, "s3:GetObject", bucket="records-cui", key=part, endpoint=WEST["s3"], session=s))
            add(_record(at(2, n) + timedelta(seconds=1), TRAINING, "kms:Decrypt", resource=KEY, session=s,
                        service="s3.amazonaws.com"))
        for n, event in enumerate(("s3:GetObject", "s3:PutObject", "kms:Decrypt", "kms:GenerateDataKey")):
            where = {"resource": KEY} if event.startswith("kms") else {"bucket": "records-cui" if n == 0 else "records-vault"}
            add(_record(at(4, n), BACKUP, event, service="backup.amazonaws.com", session=s, **where))
        for hour in range(0, 18, 3):
            add(_record(at(hour, 10), APP, "secretsmanager:GetSecretValue", endpoint="vpce-0west-secrets", session=s,
                        resource=f"arn:{P}:secretsmanager:us-gov-west-1:{CASEWORK}:secret:casework-db"))
            add(_record(at(hour, 20), INFERENCE, "bedrock:InvokeModel", endpoint=WEST["bedrock"], resource=MODEL, session=s))
        if day.weekday() < 5:
            out.extend(_athena_read(at(12, 30), s, endpoint=WEST["athena"]))
            add(_record(at(15), ANALYST, "s3:GetObject", bucket="records-cui", key="dictionary.csv", ip=OFFICE, session=s))
            add(_record(at(14, 5), OLD, "s3:GetObject", bucket="records-cui", owner=RECORDS, ip=OFFICE, session=s,
                        error="AccessDenied"))
            add(_record(at(16), NOTEBOOK, "s3:GetObject", bucket="sandbox-synthetic", ip=OFFICE, session=s))
            add(_record(at(3), STAGING_TRAINING, "s3:GetObject", bucket="staging-synthetic", endpoint="vpce-0staging-s3",
                        session=s))
        if day.weekday() == 6:
            for host in ("a", "b"):
                add(_record(at(5, 30), HOST, "s3:GetObject", bucket="aws-ssm-us-gov-west-1", owner=AWS_TOOLS,
                            key=f"patch/baseline-{host}.json", endpoint=WEST["s3"], session=s + host))
        if day.weekday() == 3:
            add(_record(at(17, 41), EXPORT, "s3:ListObjectsV2", bucket="records-cui", ip=CONTRACTOR))
            add(_record(at(17, 42), EXPORT, "s3:GetObject", bucket="records-cui", key="extract/full.csv", ip=CONTRACTOR))
        if day.day == 3:
            for n in range(2):
                add(_record(at(6, n), RESTORE, "s3:GetObject", bucket="records-vault-east", key=f"restore/{n}.bak", session=s,
                            endpoint="vpce-0east-s3", region="us-gov-east-1"))
        linked = _role(RECORDS, "aws-service-role/rds.amazonaws.com/AWSServiceRoleForRDS")
        add(_record(at(1), linked, "kms:Decrypt", resource=KEY, service="rds.amazonaws.com", session=s))
        delivery = _record(at(0, 5), BACKUP, "s3:PutObject", bucket="org-trail", owner=ARCHIVE)
        delivery["userIdentity"] = {"type": "AWSService", "invokedBy": "cloudtrail.amazonaws.com"}
        add(delivery)
        add(_record(at(13), _role(MANAGEMENT, "org-pipeline"), "organizations:ListPolicies", ip=OFFICE, session=s))
    out = [r for r in out if r["eventTime"] <= END.strftime("%Y-%m-%dT%H:%M:%SZ")]
    out.sort(key=lambda r: r["eventTime"])
    return json.dumps(out)


def records() -> list[dict[str, Any]]:
    return json.loads(records_text())


def policy_text() -> str:
    return json.dumps(
        {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Sid": "DenyDataOutsideOurNetworks",
                    "Effect": "Deny",
                    "Action": [
                        "s3:GetObject",
                        "s3:PutObject",
                        "s3:ListBucket",
                        "kms:Decrypt",
                        "kms:GenerateDataKey",
                        "bedrock:InvokeModel",
                        "secretsmanager:GetSecretValue",
                    ],
                    "Resource": "*",
                    "Condition": {
                        "StringNotEqualsIfExists": {"aws:SourceVpc": ["vpc-0prod-west"]},
                        "NotIpAddressIfExists": {"aws:SourceIp": ["198.51.100.0/24"]},
                        "ArnNotLikeIfExists": {"aws:PrincipalArn": ["arn:aws:iam::*:role/break-glass-admin"]},
                    },
                },
                {
                    "Sid": "DenyDataToOutsideBuckets",
                    "Effect": "Deny",
                    "Action": ["s3:GetObject", "s3:PutObject"],
                    "Resource": "*",
                    "Condition": {"StringNotEqualsIfExists": {"aws:ResourceOrgID": ORG}},
                },
            ],
        },
        indent=2,
    )


def _cases() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    t = END
    vault = {"bucket": "records-vault-east", "region": "us-gov-east-1"}
    stolen = [
        ("Stolen training role keys read records from the internet", RECORDS,
         "Keys copied off a training host, used from an address that is not ours.",
         [_record(t, TRAINING, "s3:GetObject", bucket="records-cui", ip=THIEF, session="x")]),
        ("Stolen reporting role keys query records through Athena", RECORDS,
         "The thief never touches the bucket. Athena reads it for them.",
         _athena_read(t, "x", ip=THIEF)),
        ("Stolen inference role keys send prompts to Bedrock from the internet", CASEWORK,
         "Prompts and answers hold case data, and the bill is ours.",
         [_record(t, INFERENCE, "bedrock:InvokeModel", resource=MODEL, ip=THIEF, session="x")]),
        ("A taken-over host copies records to an outside bucket", RECORDS,
         "The call leaves through our own endpoint, so the network rule alone does not see it.",
         [_record(t, HOST, "s3:PutObject", bucket="drop-zone", owner=STRANGER, endpoint=WEST["s3"], session="x")]),
        ("Stolen restore role keys read the vault from the internet", RECORDS,
         "A backup copy is the same data with fewer people watching it.",
         [_record(t, RESTORE, "s3:GetObject", ip=THIEF, session="x", **vault)]),
        ("Stolen staging keys read test data from the internet", STAGING, "The same rule, one environment down.",
         [_record(t, STAGING_TRAINING, "s3:GetObject", bucket="staging-synthetic", ip=THIEF, session="x")]),
        ("Stolen notebook keys read sandbox data from the internet", SANDBOX, "The same rule, in the sandbox.",
         [_record(t, NOTEBOOK, "s3:GetObject", bucket="sandbox-synthetic", ip=THIEF, session="x")]),
    ]
    secret = f"arn:{P}:secretsmanager:us-gov-east-1:{CASEWORK}:secret:casework-db"
    needed = [
        ("Break-glass admin reads a secret from a hotel network", CASEWORK,
         "The night the office network is down is the night this has to work.",
         [_record(t, BREAK_GLASS, "secretsmanager:GetSecretValue", resource=secret, ip=HOTEL, session="x")]),
        ("Casework fails over to the recovery region", CASEWORK,
         "Not in any log: it has not happened yet.",
         [_record(t, APP, "secretsmanager:GetSecretValue", resource=secret, endpoint="vpce-0east-secrets",
                  session="x", region="us-gov-east-1")]),
    ]

    def rows(cases: list[Any]) -> list[dict[str, Any]]:
        return [{"name": n, "account": a, "why": w, "records": r} for n, a, w, r in cases]

    return rows(stolen), rows(needed)


@lru_cache(maxsize=1)
def org_text() -> str:
    stolen, needed = _cases()

    def node(i: str, name: str, parent: str | None, kind: str) -> dict[str, Any]:
        extra = ["stay-in-govcloud-regions"] if kind == "root" else []
        return {"id": i, "name": name, "parent": parent, "kind": kind, "policies": ["FullAWSAccess", *extra]}

    def job(name: str, owner: str, caller: str, hours: float, fails: str, data: str, note: str) -> dict[str, Any]:
        return {"name": name, "owner": owner, "caller": caller, "account": caller.split(":")[4], "every_hours": hours,
                "on_failure": fails, "data": data, "note": note}

    everything = {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": "*", "Resource": "*"}]}
    regions = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "DenyOtherRegions",
                "Effect": "Deny",
                "NotAction": ["iam:*", "organizations:*", "sts:*", "route53:*", "support:*"],
                "Resource": "*",
                "Condition": {"StringNotEquals": {"aws:RequestedRegion": ["us-gov-west-1", "us-gov-east-1"]}},
            }
        ],
    }
    plain = [TRAINING, REPORTING, HOST, RESTORE, INFERENCE, APP, OLD, ANALYST, BREAK_GLASS, STAGING_TRAINING, NOTEBOOK]
    return json.dumps(
        {
            "id": ORG,
            "partition": P,
            "management": MANAGEMENT,
            "nodes": [
                node("r-root", "Root", None, "root"),
                node("ou-security", "Security", "r-root", "ou"),
                node("ou-infrastructure", "Infrastructure", "r-root", "ou"),
                node("ou-workloads", "Workloads", "r-root", "ou"),
                node("ou-production", "Production", "ou-workloads", "ou"),
                node("ou-staging", "Staging", "ou-workloads", "ou"),
                node("ou-sandbox", "Sandbox", "r-root", "ou"),
                node(MANAGEMENT, "management", "r-root", "account"),
                node(ARCHIVE, "log-archive", "ou-security", "account"),
                node(NETWORK, "network", "ou-infrastructure", "account"),
                node(RECORDS, "records-prod", "ou-production", "account"),
                node(CASEWORK, "casework-prod", "ou-production", "account"),
                node(STAGING, "records-staging", "ou-staging", "account"),
                node(SANDBOX, "sandbox-1", "ou-sandbox", "account"),
            ],
            "policies": {"FullAWSAccess": everything, "stay-in-govcloud-regions": regions},
            "vpcs": {
                "vpc-0prod-west": {"name": "the production VPC (us-gov-west-1)"},
                "vpc-0recovery-east": {"name": "the recovery VPC (us-gov-east-1)"},
                "vpc-0staging": {"name": "the staging VPC"},
            },
            "endpoints": {
                **{e: {"vpc": "vpc-0prod-west", "account": NETWORK} for e in [*WEST.values(), "vpce-0west-secrets"]},
                **{e: {"vpc": "vpc-0recovery-east", "account": NETWORK} for e in ("vpce-0east-s3", "vpce-0east-secrets")},
                "vpce-0staging-s3": {"vpc": "vpc-0staging", "account": STAGING},
            },
            "roles": {BACKUP: {"used_by_service": "backup.amazonaws.com"}, **{r: {} for r in plain}},
            "resource_owners": {"aws-ssm-us-gov-west-1": AWS_TOOLS},
            "workloads": [
                job("Nightly backup copy", "Platform", BACKUP, 24, "silent", "CUI, PII, PHI",
                    "Nobody notices until a restore is needed."),
                job("Caseload reporting", "Program office", REPORTING, 24, "silent", "CUI, PII",
                    "The report repeats yesterday's numbers."),
                job("Host patching", "Platform", HOST, 168, "silent", "none",
                    "Hosts drift out of their patch deadline."),
                job("Monthly restore test", "Platform", RESTORE, 720, "pages", "CUI, PII, PHI",
                    "The contingency plan test fails."),
                job("Records model training", "ML team", TRAINING, 24, "pages", "CUI, PHI", "The nightly model is stale."),
                job("Casework inference", "ML team", INFERENCE, 3, "pages", "PII", "Caseworkers lose suggestions."),
                job("Casework application", "Casework team", APP, 3, "pages", "CUI, PII", "The application cannot start."),
                job("Records analysts", "Program office", ANALYST, 24, "pages", "CUI", "Analysts are locked out."),
                job("Staging model training", "ML team", STAGING_TRAINING, 24, "pages", "synthetic", "Staging run fails."),
                job("Sandbox notebooks", "ML team", NOTEBOOK, 24, "pages", "synthetic", "Notebooks cannot read data."),
            ],
            "must_not_work": stolen,
            "must_work": needed,
        },
        indent=2,
    )
