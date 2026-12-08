"""The collector's checks. Code decides every pass and fail; missing data is a failure, never a skip."""
import hashlib
import json
from datetime import date

from sec.snapshot import AS_OF

SOC2 = {
    "CC6.1": "Logical access security",
    "CC6.2": "Registering and removing users",
    "CC6.3": "Least privilege",
    "CC6.6": "Protection against outside threats",
    "CC6.7": "Protecting data in transit and at rest",
    "CC6.8": "Preventing malicious software",
    "CC7.1": "Detecting configuration change and vulnerabilities",
    "CC7.2": "Monitoring for anomalies",
    "CC8.1": "Change management",
}
ADMIN_STALE_DAYS = 90


class Missing(Exception):
    pass


def get(node, *path):
    for key in path:
        if not isinstance(node, dict) or key not in node:
            raise Missing(".".join(path))
        node = node[key]
    return node


def _rows(items, name, ok, observed):
    if not isinstance(items, list) or not items:
        raise Missing("empty list")
    out = []
    for item in items:
        try:
            out.append((str(item[name]), bool(ok(item)), observed(item)))
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            out.append((str(item.get(name, "?")) if isinstance(item, dict) else "?", False, f"not collected ({e})"))
    return out


def _one(resource, value, ok):
    return [(resource, ok(value), f"{value}")]


def _active(s):
    return [u for u in get(s, "okta", "users") if u.get("status") == "ACTIVE"]


def _age(day):
    return (date.fromisoformat(AS_OF) - date.fromisoformat(day)).days


def _offboarded(s):
    gone = set(get(s, "hr", "terminated"))
    return _rows(get(s, "okta", "users"), "login", lambda u: not (u["login"] in gone and u["status"] == "ACTIVE"),
                 lambda u: f"status {u['status']}" + (", HR says left" if u["login"] in gone else ""))


def _check(cid, title, criterion, source, owner, sev, required, fix, run):
    return {"id": cid, "title": title, "criterion": criterion, "source": source, "owner": owner, "sev": sev,
            "required": required, "fix": fix, "run": run}


CHECKS = [
    _check("IAM-1", "Multi-factor sign-in on every active account", "CC6.1", "okta", "IT", "high",
           "at least one MFA factor", "Enforce the MFA enrolment policy for the account",
           lambda s: _rows(_active(s), "login", lambda u: u["mfa_factors"], lambda u: f"factors {u['mfa_factors']}")),
    _check("IAM-2", "Leavers are deactivated", "CC6.2", "okta", "IT", "high",
           "no active account for a person HR lists as gone", "Deactivate the account and revoke its sessions", _offboarded),
    _check("IAM-3", "Admin roles are in use", "CC6.3", "okta", "Security", "medium",
           f"admins signed in within {ADMIN_STALE_DAYS} days", "Remove the unused admin role",
           lambda s: _rows([u for u in _active(s) if u.get("admin_roles")], "login",
                           lambda u: _age(u["last_login"]) <= ADMIN_STALE_DAYS,
                           lambda u: f"{u['admin_roles']}, last sign-in {_age(u['last_login'])} days ago")),
    _check("MAIL-1", "No automatic forwarding outside the company", "CC6.6", "google_workspace", "IT", "high",
           "external auto-forwarding off", "Turn off external auto-forwarding in Gmail settings",
           lambda s: [("mail domain", get(s, "google_workspace", "external_auto_forwarding") is False,
                       f"forwarding allowed: {get(s, 'google_workspace', 'external_auto_forwarding')}")]),
    _check("MAIL-2", "Spoofed mail is rejected (DMARC)", "CC6.6", "google_workspace", "IT", "medium",
           "DMARC policy quarantine or reject", "Move the DMARC record to p=quarantine, then p=reject",
           lambda s: _one("mail domain", get(s, "google_workspace", "dmarc_policy"), lambda v: v in ("quarantine", "reject"))),
    _check("GIT-1", "Production code needs a second person", "CC8.1", "github", "Engineering", "high",
           "1+ required review, admins included", "Require one approving review and include administrators",
           lambda s: _rows(get(s, "github", "repos"), "name",
                           lambda r: r["required_reviews"] >= 1 and r["enforce_admins"] is True,
                           lambda r: f"reviews {r['required_reviews']}, admins included {r['enforce_admins']}")),
    _check("GIT-2", "Secrets are blocked before they are pushed", "CC7.1", "github", "Engineering", "high",
           "secret scanning and push protection on", "Enable push protection on the repository",
           lambda s: _rows(get(s, "github", "repos"), "name",
                           lambda r: r["secret_scanning"] is True and r["push_protection"] is True,
                           lambda r: f"scanning {r['secret_scanning']}, push protection {r['push_protection']}")),
    _check("AWS-1", "Access keys are rotated", "CC6.1", "aws", "Platform", "medium",
           "access keys 90 days old or younger", "Replace the key with a role, or rotate it",
           lambda s: _rows(get(s, "aws", "access_keys"), "user", lambda k: k["age_days"] <= 90,
                           lambda k: f"{k['age_days']} days old")),
    _check("AWS-2", "Storage is private and encrypted", "CC6.7", "aws", "Platform", "high",
           "public access block on, encryption on", "Turn on the public access block for the bucket",
           lambda s: _rows(get(s, "aws", "s3_buckets"), "name",
                           lambda b: b["public_access_block"] is True and b["encrypted"] is True,
                           lambda b: f"public block {b['public_access_block']}, encrypted {b['encrypted']}")),
    _check("AWS-3", "Audit logs are complete and tamper-evident", "CC7.2", "aws", "Platform", "medium",
           "multi-region trail with log file validation", "Enable log file validation on the trail",
           lambda s: [("cloudtrail", get(s, "aws", "cloudtrail", "multi_region") is True
                       and get(s, "aws", "cloudtrail", "log_validation") is True,
                       f"multi-region {get(s, 'aws', 'cloudtrail', 'multi_region')}, validation "
                       f"{get(s, 'aws', 'cloudtrail', 'log_validation')}")]),
    _check("MAC-1", "Laptop disks are encrypted", "CC6.7", "mdm", "IT", "high",
           "FileVault on", "Push the FileVault profile and escrow the recovery key",
           lambda s: _rows(get(s, "mdm", "devices"), "serial", lambda d: d["filevault"] is True,
                           lambda d: f"FileVault {d['filevault']}")),
    _check("MAC-2", "Endpoint protection is running", "CC6.8", "mdm", "Security", "high",
           "endpoint agent present", "Deploy the endpoint agent through MDM",
           lambda s: _rows(get(s, "mdm", "devices"), "serial", lambda d: d["edr_agent"] is True,
                           lambda d: f"agent {d['edr_agent']}")),
    _check("MAC-3", "macOS is on a supported release", "CC7.1", "mdm", "IT", "medium",
           "macOS 14 or later", "Enforce the update through MDM with a deadline",
           lambda s: _rows(get(s, "mdm", "devices"), "serial",
                           lambda d: int(str(d["os_version"]).split(".")[0]) >= 14,
                           lambda d: f"macOS {d['os_version']}")),
]
BY_ID = {c["id"]: c for c in CHECKS}


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def evaluate(snapshot: dict) -> dict:
    matrix = []
    for c in CHECKS:
        try:
            rows = c["run"](snapshot)
        except (Missing, KeyError, TypeError, ValueError, AttributeError) as e:
            rows = [(c["source"], False, f"not collected ({e})")]
        results = [{"resource": r, "ok": ok, "observed": seen} for r, ok, seen in rows]
        matrix.append({k: c[k] for k in ("id", "title", "criterion", "source", "owner", "sev", "required", "fix")}
                      | {"results": results, "ok": all(r["ok"] for r in results),
                         "source_sha256": digest(snapshot.get(c["source"]))})
    criteria = []
    for cid, name in SOC2.items():
        mine = [m for m in matrix if m["criterion"] == cid]
        criteria.append({"id": cid, "name": name, "checks": [m["id"] for m in mine],
                         "ok": all(m["ok"] for m in mine),
                         "failing": [m["id"] for m in mine if not m["ok"]]})
    return {"as_of": AS_OF, "matrix": matrix, "criteria": criteria,
            "failing": sum(not m["ok"] for m in matrix), "passing": sum(m["ok"] for m in matrix)}


def drift(before: dict | None, after: dict) -> dict:
    def bad(run):
        return {(m["id"], r["resource"]) for m in run["matrix"] for r in m["results"] if not r["ok"]}

    if before is None:
        return {"new": [], "fixed": []}
    a, b = bad(before), bad(after)
    return {"new": [f"{i} {r}" for i, r in sorted(b - a)], "fixed": [f"{i} {r}" for i, r in sorted(a - b)]}


def remediate(snapshot: dict, check_id: str, resource: str) -> None:
    """Simulates the change an approved fix would make, so that re-collection shows it."""
    s = snapshot

    def pick(items, key):
        return next(i for i in items if i[key] == resource)

    if check_id == "IAM-1":
        pick(s["okta"]["users"], "login")["mfa_factors"] = ["webauthn"]
    elif check_id == "IAM-2":
        pick(s["okta"]["users"], "login")["status"] = "DEPROVISIONED"
    elif check_id == "IAM-3":
        pick(s["okta"]["users"], "login")["admin_roles"] = []
    elif check_id == "MAIL-1":
        s["google_workspace"]["external_auto_forwarding"] = False
    elif check_id == "MAIL-2":
        s["google_workspace"]["dmarc_policy"] = "quarantine"
    elif check_id == "GIT-1":
        pick(s["github"]["repos"], "name").update(required_reviews=1, enforce_admins=True)
    elif check_id == "GIT-2":
        pick(s["github"]["repos"], "name").update(secret_scanning=True, push_protection=True)
    elif check_id == "AWS-1":
        pick(s["aws"]["access_keys"], "user")["age_days"] = 0
    elif check_id == "AWS-2":
        pick(s["aws"]["s3_buckets"], "name").update(public_access_block=True, encrypted=True)
    elif check_id == "AWS-3":
        s["aws"]["cloudtrail"].update(multi_region=True, log_validation=True)
    elif check_id == "MAC-1":
        pick(s["mdm"]["devices"], "serial")["filevault"] = True
    elif check_id == "MAC-2":
        pick(s["mdm"]["devices"], "serial")["edr_agent"] = True
    elif check_id == "MAC-3":
        pick(s["mdm"]["devices"], "serial")["os_version"] = "15.2"
