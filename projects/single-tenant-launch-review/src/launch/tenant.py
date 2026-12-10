"""One tenant template: Terraform, the security review and the recovery test all read the same settings."""

from __future__ import annotations

FIXED = {"db_engine": "postgres", "rpo_target_min": 15, "rto_target_min": 60}

TENANTS = {
    "bank-draft": {
        "title": "Large bank, as first drafted",
        "blurb": "Copied from the fintech default. Start here.",
        "settings": {
            "name": "northbank", "region": "us-east-1", "standby_region": "", "own_kms_key": False, "public_db": False,
            "sso_required": True, "standing_admin": True, "audit_log_days": 90, "backup_every_min": 60,
            "restore_tested": False, "restore_min": 95,
        },
    },
    "bank-ready": {
        "title": "Large bank, after the fixes",
        "blurb": "Same bank, every finding closed.",
        "settings": {
            "name": "northbank", "region": "us-east-1", "standby_region": "us-west-2", "own_kms_key": True, "public_db": False,
            "sso_required": True, "standing_admin": False, "audit_log_days": 400, "backup_every_min": 5,
            "restore_tested": True, "restore_min": 22,
        },
    },
    "fintech": {
        "title": "Fast-moving fintech",
        "blurb": "Lighter contract, one gap left.",
        "settings": {
            "name": "quickpay", "region": "us-west-2", "standby_region": "us-east-1", "own_kms_key": True, "public_db": True,
            "sso_required": True, "standing_admin": False, "audit_log_days": 365, "backup_every_min": 15,
            "restore_tested": True, "restore_min": 40,
        },
    },
}

# id, title, SOC 2 criterion, setting, passes(value), fix value, fix in words, effort in engineer-days
CONTROLS = [
    ("KEY", "Data encrypted with a key only this tenant uses", "CC6.1", "own_kms_key", lambda v: v is True, True, "Create a per-tenant KMS key", 2),
    ("NET", "Database not reachable from the internet", "CC6.6", "public_db", lambda v: v is False, False, "Move the database to private subnets", 3),
    ("SSO", "People sign in through the bank's single sign-on", "CC6.1", "sso_required", lambda v: v is True, True, "Require SAML single sign-on", 2),
    ("ADM", "No standing admin access to production", "CC6.3", "standing_admin", lambda v: v is False, False, "Switch to time-limited, approved access", 5),
    ("LOG", "Audit logs kept at least a year", "CC7.2", "audit_log_days", lambda v: v >= 365, 400, "Raise log retention to 400 days", 1),
    ("DR", "A standby copy exists in a second region", "A1.2", "standby_region", lambda v: bool(v), "us-west-2", "Replicate to a second region", 8),
    ("RPO", "At most 15 minutes of data can be lost", "A1.2", "backup_every_min", lambda v: v <= 15, 5, "Turn on 5-minute point-in-time backups", 2),
    ("TEST", "A restore has been rehearsed and the data checked", "A1.3", "restore_tested", lambda v: v is True, True, "Run and record a restore rehearsal", 3),
]
IDS = [c[0] for c in CONTROLS]
# Findings a bank's review stops on come first; the rest is roadmap order by effort.
BLOCKING = {"KEY", "NET", "ADM", "DR", "TEST"}


def _hcl(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v) if isinstance(v, int) else f'"{v}"'


def terraform(s: dict) -> str:
    keys = ["region", "standby_region", "own_kms_key", "public_db", "sso_required", "standing_admin", "audit_log_days", "backup_every_min"]
    body = "\n".join(f"  {k:<17}= {_hcl(s[k])}" for k in keys)
    return f'module "tenant_{s["name"]}" {{\n  source           = "./modules/single-tenant"\n  tenant           = "{s["name"]}"\n  db_engine        = "{FIXED["db_engine"]}"\n{body}\n}}\n'


def review(s: dict) -> list[dict]:
    out = []
    for cid, title, soc2, key, ok, _, fix, days in CONTROLS:
        passed = ok(s[key])
        out.append({"id": cid, "title": title, "soc2": soc2, "passed": passed, "evidence": f"{key} = {_hcl(s[key])}",
                    "fix": "" if passed else fix, "days": 0 if passed else days, "blocking": not passed and cid in BLOCKING})
    return out


def recovery(s: dict) -> dict:
    """Region-loss rehearsal. Without a standby region there is nowhere to restore to."""
    rpo = s["backup_every_min"]
    if not s["standby_region"]:
        return {"steps": [{"at": 0, "what": f"{s['region']} is lost"}, {"at": None, "what": "No standby region: service stays down"}],
                "rto_min": None, "rpo_min": rpo, "validated": False, "passed": False,
                "summary": "Failed: there is no second region to restore into."}
    total = s["restore_min"]
    steps = [{"at": 0, "what": f"{s['region']} is lost"}, {"at": 5, "what": "On-call confirms and declares the incident"},
             {"at": max(6, round(total * 0.7)), "what": f"Database restored in {s['standby_region']}"},
             {"at": total, "what": "Service healthy, traffic moved"}]
    rto_ok, rpo_ok, checked = total <= FIXED["rto_target_min"], rpo <= FIXED["rpo_target_min"], s["restore_tested"]
    misses = []
    if not rto_ok:
        misses.append(f"back in {total} min, target {FIXED['rto_target_min']}")
    if not rpo_ok:
        misses.append(f"{rpo} min of data lost, target {FIXED['rpo_target_min']}")
    if not checked:
        misses.append("restored data was never checked")
    return {"steps": steps, "rto_min": total, "rpo_min": rpo, "validated": checked, "passed": not misses,
            "summary": ("Failed: " + "; ".join(misses) + ".") if misses else f"Passed: back in {total} min with at most {rpo} min of data lost."}


def assess(s: dict) -> dict:
    controls = review(s)
    drill = recovery(s)
    todo = sorted((c for c in controls if not c["passed"]), key=lambda c: (not c["blocking"], c["days"]))
    blocking = sum(c["blocking"] for c in todo)
    if not todo and drill["passed"]:
        verdict = "Ready for the bank's security review"
    elif blocking or not drill["passed"]:
        verdict = "Not ready to launch"
    else:
        verdict = "Ready with follow-ups"
    return {"terraform": terraform(s), "controls": controls, "recovery": drill, "verdict": verdict,
            "ready": not todo and drill["passed"], "roadmap": todo, "days": sum(c["days"] for c in todo), "blocking": blocking}


def fixed(s: dict) -> dict:
    out = dict(s)
    for _, _, _, key, ok, value, _, _ in CONTROLS:
        if not ok(out[key]):
            out[key] = value
    out["restore_min"] = min(out["restore_min"], 22)
    return out
