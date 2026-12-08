"""Synthetic estate for a fictional card-and-payouts fintech. No real people, hosts or keys."""

_NAMES = ["ana", "bo", "cy", "dee", "eli", "fay", "gus", "hana", "ivo", "jo", "kai", "lea",
          "max", "nia", "oz", "pia", "quin", "rae", "sol", "tia", "uma", "vic", "wes", "xan"]
_ROLES = ["eng", "eng", "eng", "eng", "eng", "eng", "ops", "ops", "finance", "finance",
          "support", "support", "support", "product", "product", "eng", "eng", "ops",
          "support", "finance", "eng", "product", "eng", "eng"]


def idp() -> dict:
    users = []
    for i, (n, r) in enumerate(zip(_NAMES, _ROLES, strict=True)):
        users.append({"email": f"{n}@example.test", "role": r, "status": "active",
                      "mfa": "webauthn" if i % 3 == 0 else "totp", "offboarded_on": None})
    users[0].update(role="admin", mfa="webauthn")
    users[1].update(role="admin", mfa="sms")
    users[2].update(role="admin", mfa="sms")
    users[11].update(email="lea.contractor@example.test", role="support", offboarded_on="2026-09-30")
    users[17].update(email="rae.old@example.test", role="ops", offboarded_on="2026-08-12")
    users[19].update(email="tia.gone@example.test", role="finance", offboarded_on="2026-07-01",
                     status="suspended")
    users.append({"email": "breakglass@example.test", "role": "breakglass", "status": "active",
                  "mfa": "webauthn", "offboarded_on": None})
    return {"users": users}


def mdm() -> dict:
    devices = []
    for i, n in enumerate(_NAMES):
        devices.append({"device": f"mbp-{n}", "owner": f"{n}@example.test", "managed": True,
                        "disk_encrypted": True, "screen_lock_min": 5, "os_patch_age_days": 6 + i % 9})
    for d in devices:
        if d["device"] in ("mbp-jo", "mbp-oz", "mbp-vic"):
            d["disk_encrypted"] = False
    return {"devices": devices}


def ci() -> dict:
    key = "AKIA" + "IOSFODNN7EXAMPLE"
    return {"repos": [
        {"repo": "payments-api", "branch_protection": False, "required_reviews": 0,
         "codeowners": False, "secret_scanning": True,
         "workflow": f"env:\n  AWS_ACCESS_KEY_ID: {key}\n  AWS_DEFAULT_REGION: us-west-2\n"},
        {"repo": "web-app", "branch_protection": True, "required_reviews": 1,
         "codeowners": True, "secret_scanning": True,
         "workflow": "env:\n  AWS_ROLE_ARN: ${{ vars.DEPLOY_ROLE_ARN }}\n"},
        {"repo": "infra", "branch_protection": True, "required_reviews": 2,
         "codeowners": True, "secret_scanning": True,
         "workflow": "permissions:\n  id-token: write\n"},
    ]}


def logging() -> dict:
    return {"sources": [
        {"source": "cloudtrail", "central": True, "retention_days": 400},
        {"source": "idp-audit", "central": True, "retention_days": 400},
        {"source": "app-auth", "central": True, "retention_days": 365},
    ], "alerts": [
        {"alert": "impossible_travel", "category": "account_takeover"},
        {"alert": "root_login", "category": "privileged_access"},
        {"alert": "breakglass_use", "category": "privileged_access"},
    ]}


def backups() -> dict:
    return {"databases": [
        {"database": "ledger-db", "backups": True, "last_restore_test_days": 410},
        {"database": "app-db", "backups": True, "last_restore_test_days": 28},
    ]}


def agents() -> dict:
    return {"agents": [
        {"agent": "support-copilot", "tools": ["read_tickets", "read_customer", "issue_refund", "create_payout"],
         "human_approval_for_money": False, "prompt_redaction": False,
         "data_to_model": ["card_number", "kyc_document"]},
        {"agent": "eng-assistant", "tools": ["read_repo", "open_pr"],
         "human_approval_for_money": True, "prompt_redaction": True, "data_to_model": ["source_code"]},
    ]}
