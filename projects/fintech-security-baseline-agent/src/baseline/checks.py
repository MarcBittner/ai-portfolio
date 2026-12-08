"""The twelve baseline checks. Each reads evidence through tools and returns findings and cleared items.

Severity is decided here, in code. A "cleared" item looked risky to a keyword scan but has the
compensating evidence a reviewer would require.
"""

import re

from baseline import estate

MONEY_TOOLS = {"issue_refund", "create_payout"}
SENSITIVE = {"card_number", "kyc_document"}
REQUIRED_ALERTS = ("account_takeover", "privileged_access", "money_movement")


def _finding(cid, control, area, resource, severity, title, evidence, why, fix, friction):
    return {"check": cid, "control": control, "area": area, "resource": resource, "severity": severity,
            "title": title, "evidence": evidence, "why": why, "fix": fix, "friction": friction}


def _cleared(cid, resource, reason):
    return {"check": cid, "resource": resource, "reason": reason}


def _policies(tool):
    return tool("tf_resources", estate.PROD, kind="aws_iam_policy")["resources"]


def iam_wildcard(tool):
    found, cleared = [], []
    alerts = {a["alert"] for a in tool("log_config", estate.PROD)["alerts"]}
    for p in _policies(tool):
        name = p["attrs"]["name"]
        for st in p["children"]:
            if st["attrs"].get("effect") == "Allow" and "*" in st["attrs"].get("actions", []) \
                    and "*" in st["attrs"].get("resources", []):
                tags = p["attrs"].get("tags", {})
                if tags.get("breakglass") == "true" and tags.get("alert_on_use") == "true" \
                        and "breakglass_use" in alerts:
                    cleared.append(_cleared("IAM-01", name, "break-glass role: tagged, and a breakglass_use "
                                            "alert exists in logging"))
                    continue
                found.append(_finding(
                    "IAM-01", "CC6.3", "Cloud IAM", name, "critical",
                    f"Policy {name} allows every action on every resource",
                    [estate.tf_evidence(p["file"], st["lines"]["actions"]),
                     estate.tf_evidence(p["file"], st["lines"]["resources"])],
                    "A CI credential with full administrator rights turns any pipeline compromise into "
                    "control of the whole cloud account, including money-movement systems.",
                    f'Replace the wildcard in {name} with the deploy actions it needs (s3:PutObject on the '
                    "release bucket, ecs:UpdateService) and assume it through OIDC.", 2))
    return found, cleared


def sg_open(tool):
    found, cleared = [], []
    for sg in tool("tf_resources", estate.PROD, kind="aws_security_group")["resources"]:
        name = sg["attrs"]["name"]
        for ing in sg["children"]:
            if "0.0.0.0/0" not in ing["attrs"].get("cidr_blocks", []):
                continue
            port = int(ing["attrs"]["from_port"])
            if sg["attrs"].get("tags", {}).get("exposure") == "public" and port in (80, 443):
                cleared.append(_cleared("NET-01", name, f"intended public listener on {port}"))
                continue
            found.append(_finding(
                "NET-01", "CC6.6", "Network edge", name, "high",
                f"{name} accepts port {port} from the whole internet",
                [estate.tf_evidence(sg["file"], ing["lines"]["cidr_blocks"])],
                "Port 22 open to the internet on an internal host invites credential stuffing and "
                "exposes the path to production.",
                "Remove the CIDR and reach the host through the identity-aware access proxy; "
                "session recording stays on.", 2))
    return found, cleared


def public_bucket(tool):
    found, cleared = [], []
    for b in tool("tf_resources", estate.PROD, kind="aws_s3_bucket")["resources"]:
        name = b["attrs"]["bucket"]
        if b["attrs"].get("acl") != "public-read":
            continue
        cls = b["attrs"].get("tags", {}).get("data_class")
        if cls == "public" and b["attrs"].get("website") is True:
            cleared.append(_cleared("DATA-01", name, "static website bucket tagged public"))
            continue
        found.append(_finding(
            "DATA-01", "C1.1", "Data stores", name, "critical" if cls in ("kyc", "financial") else "high",
            f"Bucket {name} is publicly readable and holds {cls} data",
            [estate.tf_evidence(b["file"], b["lines"]["acl"]),
             estate.tf_evidence(b["file"], b["lines"]["tags"])],
            "Identity documents uploaded for KYC are readable by anyone with the URL: a reportable "
            "incident for a bank partner.",
            'Set acl = "private", add a public access block, and serve uploads through signed URLs.', 1))
    return found, cleared


def kms_rotation(tool):
    found = []
    for k in tool("tf_resources", estate.PROD, kind="aws_kms_key")["resources"]:
        if k["attrs"].get("enable_key_rotation") is False:
            purpose = k["attrs"].get("tags", {}).get("purpose", "")
            found.append(_finding(
                "KEY-01", "CC6.7", "Keys", f"kms/{purpose}", "low",
                f"KMS key for {purpose} has automatic rotation off",
                [estate.tf_evidence(k["file"], k["lines"]["enable_key_rotation"])],
                "Rotation limits exposure if a key leaks. Data keys wrapped by this key are protected "
                "by envelope encryption, so the residual risk is small.",
                "Turn rotation on and re-wrap legacy data keys in a batch job. The re-wrap needs a "
                "release freeze, which costs more than the risk it removes today.", 4))
    return found, []


def money_alerts(tool):
    cfg = tool("log_config", estate.PROD)
    have = {a["category"] for a in cfg["alerts"]}
    found = []
    for cat in REQUIRED_ALERTS:
        if cat not in have:
            found.append(_finding(
                "LOG-01", "CC7.2", "Detection", f"alerts/{cat}", "high",
                f"No alert exists for {cat.replace('_', ' ')}",
                [estate.absence_evidence("logging.json", "alerts", "category", cat)],
                "Payout abuse is the loss an account-takeover ring is after; without a rule on payout "
                "volume and new destinations it is found by the customer, not by us.",
                "Add two rules on the central log store: payout volume above the 30-day p99 per account, "
                "and the first payout to a new destination within 24 h of a credential reset.", 2))
    return found, []


def admin_mfa(tool):
    found = []
    bad = [u for u in tool("idp_users", estate.CORP)["records"]
           if u["role"] == "admin" and u["mfa"] != "webauthn" and u["status"] == "active"]
    if bad:
        found.append(_finding(
            "IDP-01", "CC6.1", "Identity", "idp/admin-mfa", "high",
            f"{len(bad)} administrators use SMS codes instead of a security key",
            [estate.json_evidence("idp.json", "users", u["email"], ["role", "mfa"]) for u in bad],
            "SMS codes are the step a support-desk social-engineering attack goes after; admins are "
            "the accounts that attack wants.",
            "Issue hardware keys to the admins first and enforce passkeys/WebAuthn for the admin group; "
            "everyone else follows on a staged rollout.", 2))
    return found, []


def offboarding(tool):
    found = []
    bad = [u for u in tool("idp_users", estate.CORP)["records"]
           if u["offboarded_on"] and u["status"] == "active"]
    if bad:
        found.append(_finding(
            "IDP-02", "CC6.2", "Identity", "idp/offboarding", "high",
            f"{len(bad)} people who left are still active in the identity provider",
            [estate.json_evidence("idp.json", "users", u["email"], ["status", "offboarded_on"])
             for u in bad],
            "Accounts of departed staff are the quietest way in, and auditors test this control on a "
            "sample of leavers.",
            "Suspend both accounts now, then drive deprovisioning from the HR system so it is automatic.", 1))
    return found, []


def disk_encryption(tool):
    found = []
    bad = [d for d in tool("mdm_devices", estate.CORP)["records"] if d["managed"] and not d["disk_encrypted"]]
    if bad:
        found.append(_finding(
            "MDM-01", "CC6.7", "Endpoints", "mdm/disk-encryption", "medium",
            f"{len(bad)} managed laptops have no disk encryption",
            [estate.json_evidence("mdm.json", "devices", d["device"], ["owner", "disk_encrypted"])
             for d in bad],
            "A lost laptop with customer data and no disk encryption is a notifiable event.",
            "Push the FileVault profile and block access from non-compliant devices until it applies.", 1))
    return found, []


def branch_review(tool):
    found = []
    bad = [r for r in tool("ci_repos", estate.CORP)["records"]
           if not r["branch_protection"] or r["required_reviews"] < 1]
    if bad:
        found.append(_finding(
            "CI-01", "CC8.1", "Pipeline", "ci/branch-protection", "high",
            f"{bad[0]['repo']} can be changed on main without a review",
            [estate.json_evidence("ci.json", "repos", r["repo"], ["branch_protection", "required_reviews"])
             for r in bad],
            "The payments service is the code that moves money; one person can ship a change to it "
            "unseen.",
            "Require one review with CODEOWNERS on payments paths; security reviews auth and money-movement "
            "diffs only, so ordinary changes stay fast.", 2))
    return found, []


def static_cloud_key(tool):
    found = []
    bad = [r for r in tool("ci_repos", estate.CORP)["records"] if re.search(r"AKIA[0-9A-Z]{16}", r["workflow"])]
    if bad:
        found.append(_finding(
            "CI-02", "CC6.1", "Pipeline", "ci/static-cloud-key", "critical",
            f"{bad[0]['repo']} deploys with a long-lived cloud access key in its workflow file",
            [estate.json_evidence("ci.json", "repos", r["repo"], ["workflow"]) for r in bad],
            "A static key in a repository outlives every person who saw it and works from anywhere.",
            "Switch the workflow to OIDC role assumption like the other repositories, then revoke the key.", 2))
    return found, []


def restore_test(tool):
    found = []
    bad = [d for d in tool("backup_status", estate.PROD)["records"] if d["last_restore_test_days"] > 180]
    if bad:
        found.append(_finding(
            "BAK-01", "A1.3", "Resilience", "backup/ledger-db", "medium",
            f"{bad[0]['database']} has not been restored from backup in {bad[0]['last_restore_test_days']} days",
            [estate.json_evidence("backups.json", "databases", d["database"],
                                  ["backups", "last_restore_test_days"]) for d in bad],
            "A backup nobody has restored is a hope, and the ledger is the one database that cannot be "
            "rebuilt from elsewhere.",
            "Schedule a monthly automated restore into an isolated account with a row-count and checksum "
            "comparison; alert on failure.", 3))
    return found, []


def agent_scope(tool):
    found = []
    bad = []
    for a in tool("agent_registry", estate.CORP)["records"]:
        money = MONEY_TOOLS & set(a["tools"])
        if (money and not a["human_approval_for_money"]) or (
                not a["prompt_redaction"] and SENSITIVE & set(a["data_to_model"])):
            bad.append(a)
    if bad:
        a = bad[0]
        found.append(_finding(
            "AGT-01", "CC6.3", "AI agents", f"agent/{a['agent']}", "critical",
            f"{a['agent']} can move money without approval and sends card and KYC data to the model unredacted",
            [estate.json_evidence("agents.json", "agents", x["agent"],
                                  ["tools", "human_approval_for_money", "prompt_redaction", "data_to_model"])
             for x in bad],
            "A prompt-injected support ticket could trigger a payout, and the card numbers sit in prompt logs.",
            "Remove create_payout, require human approval on refunds, and redact card and KYC fields before "
            "any model call; log every tool call with the ticket id.", 2))
    return found, []


CHECKS = [
    ("IAM-01", "Wildcard IAM policies", iam_wildcard), ("NET-01", "Internet-open ports", sg_open),
    ("DATA-01", "Public data stores", public_bucket), ("KEY-01", "Key rotation", kms_rotation),
    ("LOG-01", "Alerts for fintech abuse", money_alerts), ("IDP-01", "Admin MFA strength", admin_mfa),
    ("IDP-02", "Offboarding", offboarding), ("MDM-01", "Laptop disk encryption", disk_encryption),
    ("CI-01", "Review on money paths", branch_review), ("CI-02", "Static cloud keys in CI", static_cloud_key),
    ("BAK-01", "Backup restore tests", restore_test), ("AGT-01", "AI agent scope and data", agent_scope),
]
