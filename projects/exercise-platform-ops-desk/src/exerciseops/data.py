"""Invented sample data for a hosted cyber training platform. Dates are fixed so results do not drift."""

from datetime import datetime

NOW = datetime(2026, 12, 21, 9, 0)
WINDOW_START = datetime(2026, 7, 1)
WINDOW_END = datetime(2026, 12, 31)

_OPEN_SSH = {
    "resource_changes": [
        {
            "address": "aws_security_group_rule.range_admin_ssh",
            "type": "aws_security_group_rule",
            "change": {
                "actions": ["create"],
                "after": {"type": "ingress", "from_port": 22, "to_port": 22, "cidr_blocks": ["0.0.0.0/0"]},
            },
        },
        {
            "address": "aws_ebs_volume.attacker_vm_disk",
            "type": "aws_ebs_volume",
            "change": {"actions": ["create"], "after": {"size": 80, "encrypted": False}},
        },
    ]
}

FIXED_PLAN = {
    "resource_changes": [
        {
            "address": "aws_security_group_rule.range_admin_ssh",
            "type": "aws_security_group_rule",
            "change": {
                "actions": ["create"],
                "after": {"type": "ingress", "from_port": 22, "to_port": 22, "cidr_blocks": ["10.20.0.0/16"]},
            },
        },
        {
            "address": "aws_ebs_volume.attacker_vm_disk",
            "type": "aws_ebs_volume",
            "change": {"actions": ["create"], "after": {"size": 80, "encrypted": True}},
        },
    ]
}


def _clean(address: str, kind: str) -> dict:
    return {"resource_changes": [{"address": address, "type": kind, "change": {"actions": ["update"], "after": {}}}]}


def seed() -> dict:
    d = datetime
    return {
        "exercises": [
            {"id": "EX-311", "name": "Ransomware response drill", "customer": "Bank customer",
             "start": d(2026, 12, 23, 14), "needs": ["range-builder", "scoring-db"]},
            {"id": "EX-312", "name": "Phishing to domain takeover", "customer": "Utility customer",
             "start": d(2027, 1, 6, 15), "needs": ["portal", "scoring-db"]},
            {"id": "EX-313", "name": "Industrial control intrusion", "customer": "Government customer",
             "start": d(2027, 1, 13, 16), "needs": ["range-builder", "image-registry"]},
        ],
        "systems": [
            {"id": "scoring-db", "name": "Scoring database", "size_gb": 180, "gb_per_min": 4.0,
             "backup_age_min": 20, "rto_min": 60, "rpo_min": 60},
            {"id": "image-registry", "name": "Range image registry", "size_gb": 900, "gb_per_min": 5.0,
             "backup_age_min": 300, "rto_min": 120, "rpo_min": 1440},
            {"id": "portal", "name": "Trainee portal database", "size_gb": 40, "gb_per_min": 3.0,
             "backup_age_min": 12, "rto_min": 30, "rpo_min": 15},
            {"id": "range-builder", "name": "Range builder state", "size_gb": 5, "gb_per_min": 1.0,
             "backup_age_min": 45, "rto_min": 30, "rpo_min": 60},
        ],
        "drills": [
            {"id": "DR-1", "system": "scoring-db", "at": d(2026, 7, 14, 10), "restore_min": 44, "data_loss_min": 18},
            {"id": "DR-2", "system": "image-registry", "at": d(2026, 10, 2, 10), "restore_min": 112, "data_loss_min": 600},
            {"id": "DR-3", "system": "portal", "at": d(2026, 11, 18, 10), "restore_min": 16, "data_loss_min": 9},
            {"id": "DR-4", "system": "range-builder", "at": d(2026, 11, 20, 10), "restore_min": 11, "data_loss_min": 30},
        ],
        "incidents": [
            {"id": "INC-88", "title": "Portal sign-in errors during a live exercise", "system": "portal", "severity": 2,
             "opened": d(2026, 10, 8, 15, 5), "resolved": d(2026, 10, 8, 15, 47),
             "review": {"at": d(2026, 10, 12), "cause": "Expired signing certificate",
                        "fix": "Automatic renewal with a 30 day alert", "owner": "Platform engineer", "due": "2026-10-30"}},
            {"id": "INC-93", "title": "Range builds timing out before the exercise start", "system": "range-builder",
             "severity": 1, "opened": d(2026, 12, 18, 13, 20), "resolved": None, "review": None},
        ],
        "releases": [
            {"id": "REL-204", "title": "Scoring API: partial credit for containment steps", "author": "Dana",
             "approver": "Lee", "shipped": d(2026, 11, 3), "tests": "passed",
             "plan": _clean("aws_ecs_service.scoring_api", "aws_ecs_service")},
            {"id": "REL-209", "title": "Portal: single sign-on for a new customer", "author": "Sam",
             "approver": "Sam", "shipped": d(2026, 11, 26), "tests": "passed",
             "plan": _clean("aws_lb_listener_rule.sso", "aws_lb_listener_rule")},
            {"id": "REL-214", "title": "Range template: new attacker machine", "author": "Dana",
             "approver": None, "shipped": None, "tests": "passed", "plan": _OPEN_SSH},
        ],
        "accounts": [
            {"id": "U-1", "person": "Dana", "role": "DevOps engineer", "mfa": True, "left": None, "disabled": None},
            {"id": "U-2", "person": "Lee", "role": "Platform engineer", "mfa": True, "left": None, "disabled": None},
            {"id": "U-3", "person": "Sam", "role": "IT support", "mfa": True, "left": None, "disabled": None},
            {"id": "U-4", "person": "Contract instructor", "role": "Range instructor", "mfa": False,
             "left": None, "disabled": None},
            {"id": "U-5", "person": "Former QA contractor", "role": "QA", "mfa": True,
             "left": d(2026, 12, 11, 17), "disabled": None},
            {"id": "U-6", "person": "Former sales engineer", "role": "Sales engineering", "mfa": True,
             "left": d(2026, 9, 4, 17), "disabled": d(2026, 9, 5, 9)},
        ],
        "environments": [
            {"id": "ENV-1", "name": "Production platform", "cloud": "AWS", "monthly_usd": 14200, "ended": None,
             "teardown": False},
            {"id": "ENV-2", "name": "Range pool for Ransomware drill", "cloud": "AWS", "monthly_usd": 6100,
             "ended": None, "teardown": False},
            {"id": "ENV-3", "name": "Range left over from EX-305", "cloud": "Azure", "monthly_usd": 3900,
             "ended": d(2026, 12, 4), "teardown": False},
            {"id": "ENV-4", "name": "Range left over from EX-308", "cloud": "AWS", "monthly_usd": 2700,
             "ended": d(2026, 12, 15), "teardown": False},
            {"id": "ENV-5", "name": "Staging", "cloud": "GCP", "monthly_usd": 2300, "ended": None, "teardown": False},
        ],
        "budget_usd": 25000,
        "responses": {},
    }
