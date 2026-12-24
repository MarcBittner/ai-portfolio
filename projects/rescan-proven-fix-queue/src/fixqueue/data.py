"""Invented sample data, dated relative to today."""
from datetime import date, timedelta

from . import rules

ACCOUNT = "111122223333"  # the account number reserved for documentation examples
CNAPP, CONFIG, ANALYZER, IMAGE = "CNAPP", "Config rules", "Access analyzer", "Image scanner"

ASSETS = {
    "exports-customer-prod": {"env": "production", "exposed": True, "data": "customer", "owner": "Data team",
                              "evidence": "Bucket ACL and bucket policy both allow public read",
                              "config": {"block_public_access": False, "policy_principal": "*"},
                              "followup": {"block_public_access": True, "policy_principal": "export-service-role"}},
    "bastion-prod-sg": {"env": "production", "exposed": True, "data": "privileged", "owner": "Platform team",
                        "evidence": "The security group allows port 22 from 0.0.0.0/0",
                        "config": {"port_22_cidr": "0.0.0.0/0"}, "followup": {"port_22_cidr": "10.20.0.0/16"}},
    "intake-api-image": {"env": "production", "exposed": True, "data": "customer", "owner": "App team",
                         "evidence": "The running tasks use an image with a flawed library",
                         "config": {"patched": False}, "followup": {"patched": True}},
    "ci-deploy-key": {"env": "production", "exposed": False, "data": "customer", "owner": "Platform team",
                      "evidence": "A 212-day-old access key is active",
                      "config": {"key_status": "Active", "key_age_days": 212}, "followup": {"key_status": "Inactive"}},
    "support-console-user": {"env": "production", "exposed": False, "data": "customer", "owner": "Identity team",
                             "evidence": "The user has no MFA device",
                             "config": {"mfa": False}, "followup": {"mfa": True}},
    "org-audit-trail": {"env": "production", "exposed": False, "data": "none", "owner": "Platform team",
                        "evidence": "Log file validation is off",
                        "config": {"validation": False}, "followup": {"validation": True}},
    "scratch-volume-snap": {"env": "sandbox", "exposed": False, "data": "none", "owner": "App team",
                            "evidence": "The snapshot is not encrypted",
                            "config": {"encrypted": False}, "followup": {"encrypted": True}},
    "marketing-site-assets": {"env": "production", "exposed": True, "data": "none", "public_by_design": True},
    "load-test-runner": {"env": "sandbox", "exposed": False, "data": "none", "deleted": True},
    "billing-queue": {"env": "production", "exposed": False, "data": "customer"},
}

# (tool, resource, check, severity, days ago first seen)
ALERTS = [
    (CNAPP, "exports-customer-prod", "public-bucket", "high", 4),
    (CONFIG, "exports-customer-prod", "public-bucket", "medium", 5),
    (ANALYZER, "exports-customer-prod", "public-bucket", "high", 3),
    (CNAPP, "bastion-prod-sg", "open-ssh", "high", 12),
    (CONFIG, "bastion-prod-sg", "open-ssh", "high", 11),
    (IMAGE, "intake-api-image", "vulnerable-image", "critical", 1),
    (CNAPP, "intake-api-image", "vulnerable-image", "high", 1),
    (CNAPP, "ci-deploy-key", "stale-key", "high", 20),
    (CNAPP, "support-console-user", "console-no-mfa", "high", 45),
    (CONFIG, "support-console-user", "console-no-mfa", "high", 44),
    (CONFIG, "org-audit-trail", "log-validation", "medium", 40),
    (CONFIG, "scratch-volume-snap", "unencrypted-snapshot", "medium", 25),
    (CNAPP, "marketing-site-assets", "public-bucket", "high", 30),
    (ANALYZER, "marketing-site-assets", "public-bucket", "high", 30),
    (CNAPP, "load-test-runner", "open-ssh", "high", 9),
    (CNAPP, "billing-queue", "queue-untagged", "info", 14),
]


def seed(today: date) -> dict:
    def ago(n):
        return today - timedelta(days=n)

    alerts = [{"tool": t, "resource": r, "check": c, "severity": s, "seen": ago(n)} for t, r, c, s, n in ALERTS]
    findings, noise = rules.triage(alerts, ASSETS)
    for f in findings:
        asset = ASSETS[f["resource"]]
        f.update(owner=asset["owner"], evidence=asset["evidence"], config=dict(asset["config"]),
                 followup=asset["followup"])
    by_resource = {f["resource"]: f for f in findings}

    # The export bucket's ticket was marked done after only the ACL was changed.
    bucket = by_resource["exports-customer-prod"]
    bucket["ticket_done"] = True
    bucket["claim"] = "bucket ACL set to private"
    bucket["history"].append({"on": ago(1), "event": f"Data team marked the ticket done: {bucket['claim']}"})

    # An acceptance that ran out yesterday, so the finding is back on its first clock.
    mfa = by_resource["support-console-user"]
    mfa.update(status="accepted", accepted_by="Head of Security", accepted_until=ago(1),
               control="Sign-in limited to the office network")
    mfa["history"].append({"on": ago(31), "event": f"Risk accepted by Head of Security until {ago(1)}"})

    return {"day": today, "findings": findings, "noise": noise, "alerts": len(alerts), "start": bucket["id"]}
