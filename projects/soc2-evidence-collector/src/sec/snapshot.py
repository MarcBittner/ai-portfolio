"""Synthetic settings, shaped like the answers of the identity, code, cloud and device APIs."""
import copy

AS_OF = "2026-12-08"


def _user(login, mfa, last, roles=(), status="ACTIVE"):
    return {"login": login, "status": status, "mfa_factors": list(mfa), "last_login": last, "admin_roles": list(roles)}


def _repo(name, reviews, admins, scanning, push):
    return {"name": name, "production": True, "required_reviews": reviews, "enforce_admins": admins,
            "secret_scanning": scanning, "push_protection": push}


def _device(serial, owner, filevault, os_version, edr, lock):
    return {"serial": serial, "owner": owner, "filevault": filevault, "os_version": os_version,
            "edr_agent": edr, "screen_lock_seconds": lock}


BASE = {
    "hr": {"terminated": ["r.okafor@example.test"]},
    "okta": {
        "min_password_length": 14,
        "users": [
            _user("a.lind@example.test", ["webauthn"], "2026-12-07", ["SUPER_ADMIN"]),
            _user("j.park@example.test", ["push"], "2026-12-06"),
            _user("m.diaz@example.test", [], "2026-12-05"),
            _user("r.okafor@example.test", ["push"], "2026-11-30"),
            _user("s.chen@example.test", ["webauthn"], "2026-08-02", ["ORG_ADMIN"]),
        ],
    },
    "google_workspace": {"two_step_enforced": True, "external_auto_forwarding": True, "dmarc_policy": "none"},
    "github": {
        "two_factor_required": True,
        "repos": [_repo("api", 1, True, True, True), _repo("web", 0, False, True, False),
                  _repo("infra", 2, True, True, True)],
    },
    "aws": {
        "root": {"mfa": True, "access_keys": 0},
        "access_keys": [{"user": "ci-deploy", "age_days": 241}, {"user": "analytics", "age_days": 31}],
        "s3_buckets": [{"name": "prod-uploads", "public_access_block": True, "encrypted": True},
                       {"name": "export-staging", "public_access_block": False, "encrypted": True}],
        "cloudtrail": {"multi_region": True, "log_validation": False},
    },
    "mdm": {
        "devices": [_device("MBP-1041", "a.lind@example.test", True, "15.2", True, 300),
                    _device("MBP-1042", "j.park@example.test", True, "15.1", True, 300),
                    _device("MBP-1043", "m.diaz@example.test", False, "13.6", False, 900)],
    },
}


def baseline() -> dict:
    return copy.deepcopy(BASE)
