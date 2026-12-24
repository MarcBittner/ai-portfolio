"""The queue's rules. Dates are passed in so the clock can be tested."""
from datetime import date, timedelta

SEVERITIES = ["low", "medium", "high", "critical"]
SLA_DAYS = {"critical": 7, "high": 30, "medium": 90, "low": 180}
MAX_ACCEPT_DAYS = 90


class Refused(Exception):
    def __init__(self, message: str, code: int = 409):
        super().__init__(message)
        self.code = code


def _public_bucket(c):
    blocked, one_role = c["block_public_access"], c["policy_principal"] != "*"
    access = f"Block Public Access is {'on' if blocked else 'off'}"
    policy = "the bucket policy names one role" if one_role else "the bucket policy still allows any principal (*)"
    return blocked or one_role, f"{access} and {policy}"


def _open_ssh(c):
    cidr = c["port_22_cidr"]
    return cidr != "0.0.0.0/0", f"The security group allows port 22 from {cidr}"


def _stale_key(c):
    state = c["key_status"]
    return state != "Active", f"The {c['key_age_days']}-day-old access key is {state.lower()}"


def _flag(key, good, bad):
    return lambda c: (True, good) if c[key] else (False, bad)


CHECKS = {
    "public-bucket": ("Customer export bucket is readable by anyone", _public_bucket),
    "open-ssh": ("SSH is open to the whole internet", _open_ssh),
    "vulnerable-image": ("Running container image has a critical library flaw",
                         _flag("patched", "The running tasks use the patched image",
                               "The running tasks still use the image with the flawed library")),
    "stale-key": ("Old IAM access key is still active", _stale_key),
    "console-no-mfa": ("Console user can sign in without MFA",
                       _flag("mfa", "MFA is enforced for the user", "The user has no MFA device")),
    "log-validation": ("CloudTrail log file validation is off",
                       _flag("validation", "Log file validation is on", "Log file validation is off")),
    "unencrypted-snapshot": ("Disk snapshot is not encrypted",
                             _flag("encrypted", "The snapshot is encrypted", "The snapshot is not encrypted")),
}


def severity_in_context(reported: str, asset: dict) -> tuple[str, str]:
    level = SEVERITIES.index(reported)
    if asset["exposed"] and asset["data"] in ("customer", "privileged"):
        up = min(level + 1, 3)
        why = f"Reachable from the internet and holds {asset['data']} " + ("data" if asset["data"] == "customer"
                                                                          else "access")
        return SEVERITIES[up], why + (": raised one level" if up > level else "")
    if asset["env"] == "sandbox" and asset["data"] == "none":
        return SEVERITIES[max(level - 1, 0)], "Sandbox resource with no data: lowered one level"
    return reported, "Scanner severity kept"


def triage(alerts: list[dict], assets: dict) -> tuple[list[dict], list[dict]]:
    """One finding per resource and check, however many tools report it. The rest is noise, with a reason."""
    groups: dict[tuple[str, str], list[dict]] = {}
    for a in alerts:
        groups.setdefault((a["resource"], a["check"]), []).append(a)
    findings, noise = [], []
    for (resource, check), group in groups.items():
        asset = assets[resource]
        tools = sorted({a["tool"] for a in group})
        reported = max((a["severity"] for a in group), key=lambda s: SEVERITIES.index(s) if s in SEVERITIES else -1)
        why_noise = ("The resource no longer exists" if asset.get("deleted")
                     else "Public by design, recorded in the asset register" if asset.get("public_by_design")
                     else "Informational only, nothing to fix" if reported == "info" else "")
        if why_noise:
            noise.append({"resource": resource, "check": check, "tools": tools, "alerts": len(group),
                          "why": why_noise})
            continue
        severity, why = severity_in_context(reported, asset)
        first = min(a["seen"] for a in group)
        findings.append({
            "id": f"F-{101 + len(findings)}", "resource": resource, "check": check, "title": CHECKS[check][0],
            "tools": tools, "alerts": len(group), "reported": reported, "severity": severity, "why": why,
            "exposed": asset["exposed"], "first_seen": first, "due": first + timedelta(days=SLA_DAYS[severity]),
            "status": "open", "reopens": 0, "ticket_done": False, "closed_on": None, "within_sla": None,
            "accepted_by": None, "accepted_until": None, "control": None,
            "history": [{"on": first, "event": f"First detected. SLA clock started ({severity})"}]})
    return findings, noise


def status(f: dict, today: date) -> str:
    if f["status"] == "accepted" and today > f["accepted_until"]:
        return "reopened" if f["reopens"] else "open"
    return f["status"]


def _log(f, today, event):
    f["history"].append({"on": today, "event": event})


def rescan(f: dict, today: date) -> dict:
    """The only way a finding closes. A failed check never moves the due date."""
    if f["status"] == "closed":
        raise Refused("Already closed by a passing rescan")
    passed, evidence = CHECKS[f["check"]][1](f["config"])
    f["evidence"] = evidence
    if passed:
        f.update(status="closed", closed_on=today, within_sla=today <= f["due"], ticket_done=False)
        _log(f, today, f"Rescan passed. {evidence}. Closed {'within' if f['within_sla'] else 'after'} SLA")
    elif f["ticket_done"]:
        f.update(status="reopened", reopens=f["reopens"] + 1, ticket_done=False)
        _log(f, today, f"Ticket said done, rescan failed. {evidence}. Reopened, due date unchanged")
    else:
        _log(f, today, f"Rescan failed. {evidence}")
    return {"passed": passed, "evidence": evidence}


def followup(f: dict, today: date) -> dict:
    """Stands in for engineering deploying the rest of the fix to the simulated resource."""
    if f["status"] == "closed":
        raise Refused("Already closed by a passing rescan")
    f["config"].update(f["followup"])
    _log(f, today, "Follow-up change deployed (simulated)")
    return rescan(f, today)


def accept(f: dict, approver: str, control: str, days: int, today: date) -> None:
    if status(f, today) == "closed":
        raise Refused("Already closed by a passing rescan")
    if f["severity"] == "critical" and f["exposed"]:
        raise Refused("A critical finding on an internet-facing resource cannot be accepted. It has to be fixed")
    if not approver.strip():
        raise Refused("Name an approver", 422)
    if approver.strip().lower() == f["owner"].lower():
        raise Refused("A team cannot accept its own risk. Name an approver outside the owning team")
    if len(control.strip()) < 20:
        raise Refused("Describe the compensating control in at least 20 characters", 422)
    if not 1 <= days <= MAX_ACCEPT_DAYS:
        raise Refused(f"An acceptance lasts 1 to {MAX_ACCEPT_DAYS} days", 422)
    f.update(status="accepted", accepted_by=approver.strip(), control=control.strip(),
             accepted_until=today + timedelta(days=days), ticket_done=False)
    _log(f, today, f"Risk accepted by {approver.strip()} until {f['accepted_until']}. Due date unchanged")
