"""Posture rules over what the sync actually stored. A partial sync gives partial findings, and the result says so."""

from __future__ import annotations

SEV = {"critical": 3, "high": 2, "medium": 1}

RULES = {
    "drive": [
        ("DRV-1", "critical", "Public link on a confidential file", lambda o: o["sharing"] == "public" and o["label"] == "confidential",
         "Anyone with the link can read a file labelled confidential.", "Turn the link off or restrict to named people."),
        ("DRV-2", "high", "Open to the domain with outside viewers", lambda o: o["sharing"] in ("domain", "link") and o["external_viewers"] > 0,
         "A domain or link share also reaches people outside the company.", "Remove outside viewers or move the file to a shared drive with a review."),
        ("DRV-3", "medium", "Public link on an unlabelled file", lambda o: o["sharing"] == "public" and o["label"] == "none",
         "A public link exists and the file has no data label, so nobody has judged it.", "Label the file, then decide whether the link stays."),
    ],
    "directory": [
        ("DIR-1", "critical", "Administrator without MFA", lambda o: o["role"] == "admin" and not o["mfa"],
         "An account that can change every setting signs in with a password only.", "Require MFA for the admin role."),
        ("DIR-2", "high", "Guest idle for 90 days or more", lambda o: o["role"] == "guest" and o["last_login_days"] >= 90,
         "An outside account keeps access it has not used for a quarter.", "Expire the guest or re-confirm the sponsor."),
        ("DIR-3", "medium", "Member without MFA", lambda o: o["role"] == "member" and not o["mfa"],
         "A regular account has no second factor.", "Enrol the user; enforce at next sign-in."),
    ],
    "apps": [
        ("APP-1", "critical", "Unverified app with admin scope", lambda o: not o["verified"] and "admin.all" in o["scopes"],
         "An app from an unverified publisher can administer the tenant.", "Revoke the grant and ask the publisher to verify."),
        ("APP-2", "high", "Broad mail scope for many users", lambda o: "read.mail.all" in o["scopes"] and o["users"] >= 50,
         "One grant reads every mailbox and 50 or more people use it.", "Narrow to per-user scope or require admin approval."),
        ("APP-3", "medium", "Unverified app with write access", lambda o: not o["verified"] and any(s.startswith("write.") for s in o["scopes"]),
         "An unverified publisher can change user data.", "Review the publisher and limit to read scope."),
    ],
}


def evaluate(connector: str, store: list[dict], source_total: int) -> dict:
    findings = []
    for rid, sev, title, test, why, fix in RULES[connector]:
        for o in store:
            if test(o):
                findings.append({"rule": rid, "severity": sev, "title": title, "object": o["id"],
                                 "name": o.get("name") or o.get("email") or o.get("app"), "why": why, "fix": fix})
    findings.sort(key=lambda f: (-SEV[f["severity"]], f["rule"], f["object"]))
    seen = len({o["id"] for o in store})
    counts = {s: sum(1 for f in findings if f["severity"] == s) for s in SEV}
    return {"findings": findings, "counts": counts, "objects_seen": seen, "objects_total": source_total,
            "complete": seen == source_total,
            "caveat": "" if seen == source_total else
            f"Partial view: {seen} of {source_total} objects were synced, so these findings are a floor, not the full picture."}
