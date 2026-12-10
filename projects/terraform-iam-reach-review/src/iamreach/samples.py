"""Fictional pull requests as `terraform show -json` output, with the matching read of the live account."""

from __future__ import annotations

import json

ACCOUNT = "111122223333"
VARIANTS = [("acme", "us-east-1"), ("globex", "eu-west-1"), ("initech", "us-west-2")]

SCENARIOS = {
    "shared-role": ("block", "PR #482: let the log shipper read export files", "Three lines on a policy called log_shipping. The role is shared."),
    "partial-read": ("incomplete", "PR #490: give the report job a queue", "Harmless in the diff, but the account refused one IAM read."),
    "narrow-grant": ("pass", "PR #486: let the invoice worker send to its queue", "One action on one queue."),
    "passrole": ("block", "PR #495: let the deploy worker pass roles", "One new statement next to an old permission."),
    "console-drift": ("block", "PR #501: move the webhook onto the support role", "The role has a policy someone attached in the console."),
    "internal-read": ("approval", "PR #503: let the billing job read invoices", "A real new path to payment data, on an internal job."),
    "deny-guard": ("pass", "PR #507: broaden artifact access", "s3:* looks alarming; an explicit Deny covers the sensitive buckets."),
    "unknown-policy": ("incomplete", "PR #511: generate the export policy from a module", "The policy text is only known after apply."),
}
GUIDED = ["shared-role", "partial-read", "narrow-grant"]


def _doc(*statements) -> str:
    return json.dumps({"Version": "2012-10-17", "Statement": [{"Effect": e, "Action": a, "Resource": r} for e, a, r in statements]})


def _res(address: str, before, after=..., after_unknown=None) -> dict:
    after = before if after is ... else after
    actions = ["no-op"] if before == after and not after_unknown else ["create"] if before is None else ["delete"] if after is None else ["update"]
    change = {"actions": actions, "before": before, "after": after}
    if after_unknown:
        change["after_unknown"] = after_unknown
    return {"address": address, "type": address.split(".")[0], "change": change}


def generate(scenario: str, seed: int = 0) -> tuple[dict, dict]:
    org, region = VARIANTS[seed]
    exports, artifacts, invoices = f"{org}-customer-exports", f"{org}-build-artifacts", f"{org}-invoices"

    def bucket(key, name, cls=""):
        return _res(f"aws_s3_bucket.{key}", {"bucket": name, "tags": {"data_class": cls} if cls else {}})

    def fn(key, name, role, public=False, before_role=None):
        def values(r):
            return {"function_name": name, "role": f"arn:aws:iam::{ACCOUNT}:role/{r}", "tags": {"exposure": "public"} if public else {}}
        return _res(f"aws_lambda_function.{key}", values(before_role or role), values(role))

    def inline(key, role, before, after=..., **kw):
        def values(p):
            return None if p is None else {"role": role, "name": key, "policy": p}
        return _res(f"aws_iam_role_policy.{key}", values(before), values(before if after is ... else after), **kw)

    logs = ("Allow", ["logs:PutLogEvents"], [f"arn:aws:logs:{region}:{ACCOUNT}:*"])
    queue = f"arn:aws:sqs:{region}:{ACCOUNT}:{org}-jobs"
    rows = [bucket("exports", exports, "pii"), bucket("artifacts", artifacts), bucket("invoices", invoices, "payment")]
    live: dict = {"roles": {}}

    if scenario == "shared-role":
        rows += [
            fn("log_shipper", "log-shipper", "shared-runtime"),
            fn("partner_webhook", "partner-webhook", "shared-runtime", public=True),
            inline("log_shipping", "shared-runtime", _doc(logs), _doc(logs, ("Allow", ["s3:GetObject"], [f"arn:aws:s3:::{org}-*/*"]))),
        ]
        live["roles"]["shared-runtime"] = {"attached": []}
    elif scenario == "partial-read":
        rows += [
            fn("report_job", "report-job", "report-runtime"),
            inline("report_queue", "report-runtime", _doc(logs), _doc(logs, ("Allow", ["sqs:SendMessage"], [queue]))),
        ]
        live["roles"]["report-runtime"] = {"call": "iam:ListAttachedRolePolicies", "error": "AccessDenied: the review role may not list policies on role/report-runtime"}
    elif scenario == "narrow-grant":
        rows += [
            fn("invoice_worker", "invoice-worker", "invoice-runtime"),
            inline("invoice_queue", "invoice-runtime", _doc(logs), _doc(logs, ("Allow", ["sqs:SendMessage"], [queue]))),
        ]
        live["roles"]["invoice-runtime"] = {"attached": []}
    elif scenario == "passrole":
        create = ("Allow", ["lambda:CreateFunction", "lambda:InvokeFunction"], [f"arn:aws:lambda:{region}:{ACCOUNT}:*", "arn:aws:lambda:us-east-1:111122223333:*"])
        rows += [
            fn("deploy_worker", "deploy-worker", "deploy-runtime"),
            inline("deploy", "deploy-runtime", _doc(create), _doc(create, ("Allow", ["iam:PassRole"], ["*"]))),
        ]
        live["roles"]["deploy-runtime"] = {"attached": []}
    elif scenario == "console-drift":
        rows += [
            fn("webhook", "partner-webhook", "support-tools", public=True, before_role="webhook-runtime"),
            inline("webhook_logs", "webhook-runtime", _doc(logs)),
            inline("support_logs", "support-tools", _doc(logs)),
        ]
        live["roles"]["webhook-runtime"] = {"attached": []}
        live["roles"]["support-tools"] = {"attached": [{"name": "tmp-debug-access", "document": _doc(("Allow", ["s3:Get*", "s3:List*"], ["*"]))}]}
    elif scenario == "internal-read":
        rows += [
            fn("billing_job", "billing-job", "billing-runtime"),
            inline("billing", "billing-runtime", _doc(logs), _doc(logs, ("Allow", ["s3:GetObject"], [f"arn:aws:s3:::{invoices}/*"]))),
        ]
        live["roles"]["billing-runtime"] = {"attached": []}
    elif scenario == "deny-guard":
        deny = ("Deny", ["s3:*"], [f"arn:aws:s3:::{exports}/*", f"arn:aws:s3:::{invoices}/*"])
        rows += [
            fn("builder", "artifact-builder", "builder-runtime", public=True),
            inline("artifacts", "builder-runtime", _doc(deny, ("Allow", ["s3:GetObject"], [f"arn:aws:s3:::{artifacts}/*"])),
                   _doc(deny, ("Allow", ["s3:*"], ["arn:aws:s3:::*"]))),
        ]
        live["roles"]["builder-runtime"] = {"attached": []}
    elif scenario == "unknown-policy":
        rows += [
            fn("exporter", "exporter", "export-runtime"),
            inline("export", "export-runtime", _doc(logs), None, after_unknown={"policy": True}),
        ]
        rows[-1]["change"] = {"actions": ["update"], "before": rows[-1]["change"]["before"], "after": {"role": "export-runtime", "name": "export"}, "after_unknown": {"policy": True}}
        live["roles"]["export-runtime"] = {"attached": []}
    else:
        raise KeyError(scenario)
    return {"format_version": "1.2", "resource_changes": rows}, live
