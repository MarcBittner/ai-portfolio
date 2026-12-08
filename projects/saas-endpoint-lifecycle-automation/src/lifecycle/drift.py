"""Compare live accounts with the HR record and the role matrix."""

from __future__ import annotations

from lifecycle.corpus import ENTITLEMENTS, ROLE_MATRIX
from lifecycle.tenant import Tenant

PATCH_LIMIT_DAYS = 14


def scan(t: Tenant) -> dict:
    findings = []
    for em, acc in sorted(t.accounts.items()):
        hr = t.hr.get(acc["name"])
        if not hr:
            findings.append({"class": "no_hr_record", "who": acc["name"], "detail": em})
            continue
        if hr["status"] == "terminated" and acc["okta"]["status"] == "ACTIVE":
            findings.append({"class": "orphan_account", "who": acc["name"],
                             "detail": f"terminated {hr['terminated_days_ago']} days ago, "
                                       "identity and apps still active"})
        if hr["status"] != "active":
            continue
        allowed = set(ROLE_MATRIX[hr["dept"]]["groups"]) | set(hr["approved_extras"])
        extra = sorted(set(acc["okta"]["groups"]) - allowed)
        missing = sorted(set(ROLE_MATRIX[hr["dept"]]["groups"]) - set(acc["okta"]["groups"]))
        for g in extra:
            priv = ENTITLEMENTS.get(g, {}).get("privileged", False)
            findings.append({"class": "unapproved_privilege" if priv else "unapproved_group",
                             "who": acc["name"], "detail": f"{g} has no approval record"})
        for g in missing:
            findings.append({"class": "missing_group", "who": acc["name"], "detail": g})
        if acc["device"]["patch_days"] > PATCH_LIMIT_DAYS:
            findings.append({"class": "device_out_of_compliance", "who": acc["name"],
                             "detail": f"{acc['device']['mdm']}: last patch {acc['device']['patch_days']} "
                                       f"days ago (limit {PATCH_LIMIT_DAYS})"})
    counts: dict[str, int] = {}
    for f in findings:
        counts[f["class"]] = counts.get(f["class"], 0) + 1
    return {"findings": findings, "counts": counts, "accounts": len(t.accounts)}
