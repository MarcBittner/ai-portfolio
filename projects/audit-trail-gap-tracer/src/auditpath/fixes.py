"""The changes a squad can ship. Each edits the facts, so the same tracer judges the result.

FIXES is in priority order: records never written come first because nothing brings them back,
then records that can be destroyed, then a pipeline that can be switched off, then proof.
A fix follows what it needs.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .facts import Bucket, Facts, Route, Trail
from .iam import like, statements

GUARDED = [
    "cloudtrail:StopLogging", "cloudtrail:DeleteTrail", "cloudtrail:UpdateTrail",
    "cloudtrail:PutEventSelectors", "eks:UpdateClusterConfig", "logs:DeleteLogGroup",
    "logs:PutSubscriptionFilter", "logs:DeleteSubscriptionFilter",
    "firehose:UpdateDestination", "firehose:DeleteDeliveryStream",
]
EXEMPT = "arn:aws:iam::*:role/break-glass-audit"
ROLE_CHANGES = ["iam:CreateRole", "iam:UpdateAssumeRolePolicy", "iam:PutRolePolicy", "iam:AttachRolePolicy"]
DAMAGING = [
    "s3:DeleteObject", "s3:DeleteObjectVersion", "s3:BypassGovernanceRetention",
    "s3:PutLifecycleConfiguration", "s3:PutBucketObjectLockConfiguration",
]
ARCHIVE = "audit-archive-account"
NEW_TRAIL = "new-audit-trail"


@dataclass(frozen=True)
class Fix:
    id: str
    title: str
    days: float
    kind: str
    needs: tuple[str, ...]
    tradeoff: str
    apply: Callable[[Facts, object], None]
    terraform: Callable[[Facts, object], str]


def _destinations(f: Facts) -> list[Bucket]:
    used = [f.trail.bucket] if f.trail else []
    groups = [f"/aws/eks/{c.name}/cluster" for c in f.clusters] + f.app_groups
    used += [f.routes[g].bucket for g in groups if g in f.routes]
    return [f.buckets[k] for k in dict.fromkeys(used) if k in f.buckets]


def _names(f: Facts) -> str:
    return ", ".join(b.name for b in _destinations(f)) or "the archive bucket"


def _groups(f: Facts) -> list[str]:
    return [f"/aws/eks/{c.name}/cluster" for c in f.clusters] + f.app_groups


def trail_scope(f, s):
    if not f.trail:
        f.trail = Trail(NEW_TRAIL, f.workload, True, True, True, False, [], None, None)
    t = f.trail
    t.logging = t.multi_region = t.global_events = True
    t.management_gap = ""


def trail_scope_hcl(f, s):
    return ('resource "aws_cloudtrail" "..." {\n  enable_logging                = true\n'
            "  is_multi_region_trail         = true\n  include_global_service_events = true\n"
            '  event_selector {\n    read_write_type           = "All"\n'
            "    include_management_events = true\n  }\n}")


def eks_audit_logs(f, s):
    for c in f.clusters:
        c.log_types += [t for t in ("audit", "authenticator") if t not in c.log_types]


def eks_hcl(f, s):
    types = sorted({t for c in f.clusters for t in c.log_types} | {"audit", "authenticator"})
    quoted = ", ".join(f'"{t}"' for t in types)
    return f'resource "aws_eks_cluster" "..." {{\n  enabled_cluster_log_types = [{quoted}]\n}}'


def keep_every_event(f, s):
    for g in _groups(f):
        if g in f.routes:
            f.routes[g].pattern = ""


def keep_hcl(f, s):
    return 'resource "aws_cloudwatch_log_subscription_filter" "..." {\n  filter_pattern = ""\n}'


def s3_data_events(f, s):
    if f.trail:
        arns = [f"arn:aws:s3:::{f.buckets[b].name}/" for b in f.phi]
        f.trail.data_values += [a for a in arns if a not in f.trail.data_values]


def data_hcl(f, s):
    arns = ", ".join(f'"arn:aws:s3:::{f.buckets[b].name}/"' for b in f.phi)
    return ('resource "aws_cloudtrail" "..." {\n  event_selector {\n    read_write_type = "All"\n'
            '    data_resource {\n      type   = "AWS::S3::Object"\n'
            f"      values = [{arns}]\n    }}\n  }}\n}}")


def archive_delivery(f, s):
    groups = _groups(f)
    outside = [b for b in _destinations(f) if b.account != f.workload]
    if outside:
        archive = outside[0]
    else:
        archive = Bucket("new.audit_archive", "new-audit-archive", ARCHIVE)
        f.buckets[archive.key] = archive
    if f.trail:
        b = f.buckets.get(f.trail.bucket)
        if (b and b.account == f.workload) or f.trail.name == NEW_TRAIL:
            f.trail.bucket = archive.key
    for g in groups:
        route = f.routes.get(g)
        if route is None:
            f.routes[g] = Route(g, "", "new-audit-stream", f.workload, archive.key)
            continue
        current = f.buckets.get(route.bucket)
        if current is None or current.account == f.workload:
            route.bucket = archive.key


def archive_hcl(f, s):
    outside = [b.name for b in _destinations(f) if b.account != f.workload]
    name = outside[0] if outside else "new-audit-archive"
    return ("# bucket owned by the log archive account, written by Firehose and CloudTrail only\n"
            'resource "aws_kinesis_firehose_delivery_stream" "..." {\n'
            f'  extended_s3_configuration {{\n    bucket_arn = "arn:aws:s3:::{name}"\n  }}\n}}')


def close_archive_grant(f, s):
    ids = f.account_ids[f.workload]
    for b in _destinations(f):
        if b.policy:
            b.policy = [
                st for st in b.policy
                if not (st.effect == "Allow"
                        and any(p == "*" or ids in p for p in st.principals or ())
                        and any(like(a, d, True) for a in st.actions for d in DAMAGING))
            ]


def grant_hcl(f, s):
    return ("# in the archive bucket policy: delete the statement that grants the workload account\n"
            "# s3:* and give investigators read access only. Keep the Firehose role's write access.\n"
            'Action = ["s3:GetObject", "s3:ListBucket"]')


def compliance_lock(f, s):
    for b in _destinations(f):
        b.versioned, b.lock_mode = True, "COMPLIANCE"
        b.lock_days = max(b.lock_days, s.required_days)


def lock_hcl(f, s):
    return (f"# buckets: {_names(f)}\n"
            'resource "aws_s3_bucket_object_lock_configuration" "..." {\n  rule {\n'
            f'    default_retention {{\n      mode = "COMPLIANCE"\n      days = {s.required_days}\n'
            "    }\n  }\n}")


def keys_out_of_reach(f, s):
    used = [b.kms for b in _destinations(f)] + ([f.trail.kms] if f.trail else [])
    for k in used:
        if k in f.keys and f.keys[k].account == f.workload:
            f.keys[k].account = ARCHIVE
            f.keys[k].policy = []


def keys_hcl(f, s):
    return ('resource "aws_kms_key" "audit" {\n  provider                = aws.log_archive\n'
            "  deletion_window_in_days = 30\n}")


def scp_guard(f, s):
    unless = {"ArnNotLike": {"aws:PrincipalArn": EXEMPT}}
    f.scps += statements({"Statement": [
        {"Sid": "ProtectAuditPipeline", "Effect": "Deny", "Action": GUARDED, "Resource": "*",
         "Condition": unless},
        {"Sid": "ProtectExemptRole", "Effect": "Deny", "Action": ROLE_CHANGES, "Resource": EXEMPT,
         "Condition": unless},
    ]}, "proposed SCP")


def scp_hcl(f, s):
    def block(sid, actions, resource):
        listed = ",\n      ".join(f'"{a}"' for a in actions)
        return (f'{{\n  Sid      = "{sid}"\n  Effect   = "Deny"\n  Action   = [\n      {listed}\n  ]\n'
                f'  Resource = "{resource}"\n'
                f'  Condition = {{ ArnNotLike = {{ "aws:PrincipalArn" = "{EXEMPT}" }} }}\n}}')

    return (block("ProtectAuditPipeline", GUARDED, "*") + ",\n"
            + block("ProtectExemptRole", ROLE_CHANGES, EXEMPT)
            + "\n# and attach it: aws_organizations_policy_attachment")


def log_validation(f, s):
    if f.trail:
        f.trail.validation = True


def validation_hcl(f, s):
    return 'resource "aws_cloudtrail" "..." {\n  enable_log_file_validation = true\n}'


FIXES = [
    Fix("trail-scope", "Record every management event in every region", 1, "lost", (),
        "The first copy of management events is free of CloudTrail charges. A second trail that records "
        "them is billed.", trail_scope, trail_scope_hcl),
    Fix("eks-audit-logs", "Turn on EKS audit and authenticator logs", 0.5, "lost", (),
        "CloudWatch ingestion grows with API traffic. Audit is usually the noisiest log type.",
        eks_audit_logs, eks_hcl),
    Fix("keep-every-event", "Forward every audit event, not a filtered part", 0.5, "lost", (),
        "More volume to deliver and store. Filter at query time instead.", keep_every_event, keep_hcl),
    Fix("s3-data-events", "Record S3 data events on PHI buckets", 1, "lost", ("trail-scope",),
        "Data events are billed per event. Scope them to PHI buckets. Object keys must not carry PHI.",
        s3_data_events, data_hcl),
    Fix("archive-delivery", "Deliver to a bucket the platform account does not own", 3, "destroyable",
        ("trail-scope",),
        "Cross-account delivery needs a bucket policy, a Firehose role and a move of saved queries. "
        "Records already written stay where they are and must be copied or kept.",
        archive_delivery, archive_hcl),
    Fix("close-archive-grant", "Remove the platform account's write and delete rights on the archive", 1,
        "destroyable", ("archive-delivery",),
        "Investigators keep read access only. Cleaning up a mistake now needs the archive team.",
        close_archive_grant, grant_hcl),
    Fix("compliance-lock", "Object Lock in compliance mode for the required period", 2, "destroyable",
        ("archive-delivery",),
        "Cannot be undone: nobody, root included, can delete or shorten. A wrong period or PHI written "
        "into a log is kept and billed to the end. Covers new objects only. Try a short period on a test "
        "bucket first.",
        compliance_lock, lock_hcl),
    Fix("keys-out-of-reach", "Move the log encryption keys out of the platform account", 1,
        "destroyable", ("archive-delivery",),
        "Only new objects use the new key. Keep the old key until the old objects are re-encrypted.",
        keys_out_of_reach, keys_hcl),
    Fix("scp-guard", "Deny changes to the audit pipeline with a service control policy", 2, "stoppable",
        ("trail-scope", "eks-audit-logs", "keep-every-event", "s3-data-events", "archive-delivery"),
        "Also blocks the deployment pipeline from changing cluster and filter settings. Changes go "
        "through the break-glass role, which needs an owner, an alarm and a ticket.",
        scp_guard, scp_hcl),
    Fix("log-validation", "Turn on CloudTrail log file validation", 0.5, "unprovable", ("trail-scope",),
        "Digest files must be kept as long as the logs they cover.", log_validation, validation_hcl),
]
