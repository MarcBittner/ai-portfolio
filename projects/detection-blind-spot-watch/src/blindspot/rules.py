"""Detections as data, each mapped to ATT&CK and shipped with regression events."""

from . import data

_ATTACK = {"type": "process_access", "process": "rundll32.exe", "signer": "Microsoft Windows", "path": "C:\\Users\\Public\\", "target": "lsass.exe"}
_BACKUP = {"type": "process_access", **data.BACKUP}
_RENAMED = {**_ATTACK, "process": "vaultsync.exe", "signer": "unsigned"}

RULES = [
    {
        "id": "lsass_read",
        "technique": "T1003.001",
        "name": "Credential dumping from LSASS memory",
        "feed": "endpoint",
        "where": {"type": "process_access", "target": "lsass.exe"},
        "count": 1,
        "exclude": [],
    },
    {
        "id": "mfa_fatigue",
        "technique": "T1621",
        "name": "MFA push fatigue",
        "feed": "identity",
        "where": {"type": "mfa_push", "result": "denied"},
        "count": 4,
        "exclude": [],
    },
    {
        "id": "cloud_logging_off",
        "technique": "T1562.008",
        "name": "Cloud audit logging disabled",
        "feed": "cloud",
        "where": {"type": "api_call", "action": "StopLogging"},
        "count": 1,
        "exclude": [],
    },
]

# Regression suite for the rule the SOC escalated: (name, event, must alert).
LSASS_TESTS = [
    ("attack: rundll32 from a public folder reads LSASS", _ATTACK, True),
    ("attack: tool renamed to vaultsync.exe, unsigned", _RENAMED, True),
    ("attack: vaultsync.exe name and path, but unsigned", {**_RENAMED, "path": data.BACKUP["path"]}, True),
    ("attack: a validly signed vaultsync.exe copied to a public folder", {**_BACKUP, "path": "C:\\Users\\Public\\"}, True),
    ("benign: the nightly backup, signed, from its install folder", _BACKUP, False),
]

FIELDS = ("process", "signer", "path")


def matches(rule: dict, e: dict) -> bool:
    if e["feed"] != rule["feed"] or any(e.get(k) != v for k, v in rule["where"].items()):
        return False
    return not any(all(e.get(k) == v for k, v in clause.items()) for clause in rule["exclude"])


def alerts(rules: list[dict], events: list[dict]) -> list[dict]:
    out = []
    for r in rules:
        groups: dict[tuple, list[dict]] = {}
        for e in events:
            if matches(r, e):
                who = e.get("user") or e.get("host")
                groups.setdefault((e["customer"], who, None if r["count"] > 1 else e["seq"]), []).append(e)
        for (customer, who, _), hits in groups.items():
            if len(hits) >= r["count"]:
                noise = all(h.get("signer") == data.BACKUP["signer"] and h.get("path") == data.BACKUP["path"] for h in hits)
                out.append({"customer": customer, "subject": who, "rule": r["id"], "technique": r["technique"], "name": r["name"], "false_positive": noise})
    return sorted(out, key=lambda a: (a["false_positive"], a["customer"], a["rule"]))


def coverage(rules: list[dict], ledger: list[dict]) -> list[dict]:
    """A technique counts for a customer only if the data its rule reads is complete."""
    health = {(row["customer"], row["feed"]): row for row in ledger}
    out = []
    for r in rules:
        for c in data.CUSTOMERS:
            row = health[(c, r["feed"])]
            lost = row["dead"] + row["missing"]
            out.append({"customer": c, "technique": r["technique"], "name": r["name"], "feed": r["feed"], "state": "blind" if lost else "covered", "lost": lost})
    return out
