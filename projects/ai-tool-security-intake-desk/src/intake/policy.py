"""Deterministic review against the AI-tool guidelines. Returns one finding per rule and a decision."""
from __future__ import annotations

from intake.data import POLICY
from intake.scopes import classify


def _f(rule, status, why, action=""):
    return {"rule": rule, "status": status, "why": why, "action": action}


def review(read: dict, scopes: list[str]) -> dict:
    facts, sc = read["facts"], classify(scopes)
    top = sc["top"]
    sensitive = top in ("sensitive", "restricted", "unknown")
    out = []

    t = facts["training"]
    if t["value"] is None:
        out.append(_f("no-training", "needs_info", "No sentence states whether customer content trains models."))
    elif t["ambiguous"]:
        out.append(_f("no-training", "needs_info", "The text contradicts itself on training; get a written answer.",
                      "ask the vendor which sentence is binding"))
    elif t["value"] == "yes":
        out.append(_f("no-training", "fail", "Customer content is used to train models."))
    elif t["value"] == "opt_out":
        out.append(_f("no-training", "condition", "Content is used unless an admin opts out.",
                      "opt out org-wide before any user signs in"))
    else:
        out.append(_f("no-training", "pass", "Content is not used for training."))

    r = facts["retention"]["value"]
    lim = POLICY["retention_restricted_days"] if sensitive else POLICY["retention_max_days"]
    if r is None:
        out.append(_f("retention", "needs_info", "No retention period stated."))
    elif facts["retention"]["ambiguous"]:
        out.append(_f("retention", "needs_info", "Retention statements disagree."))
    elif r > POLICY["retention_max_days"]:
        out.append(_f("retention", "fail", f"Kept {_days(r)}; the limit is {POLICY['retention_max_days']} days."))
    elif r > lim:
        out.append(_f("retention", "fail", f"Kept {_days(r)} with {top} scopes; the limit is {lim} days."))
    else:
        out.append(_f("retention", "pass", f"Kept {_days(r)}; limit {lim} days."))

    a = facts["attestation"]["value"]
    if a == "attested":
        out.append(_f("attestation", "pass", "Independent report (SOC 2 Type 2 or ISO 27001) stated."))
    elif sensitive:
        out.append(_f("attestation", "fail", "Sensitive scopes need an independent report; none is attested."))
    else:
        out.append(_f("attestation", "condition", "No independent report; acceptable only for basic scopes.",
                      "re-review at the 90-day mark"))

    s = facts["sso"]["value"]
    if s == "sso+scim":
        out.append(_f("sso-scim", "pass", "SSO and SCIM available, so same-day deprovisioning is automatable."))
    elif s == "sso":
        out.append(_f("sso-scim", "condition", "SSO but no SCIM on the plan we would buy.",
                      "add the tool to the leaver checklist; confirm account removal in 24 hours"))
    else:
        out.append(_f("sso-scim", "fail", "No SSO; accounts cannot be removed centrally."))

    sub = facts["subprocessors"]["value"]
    if sub == "listed":
        out.append(_f("subprocessors", "pass", "Subprocessors are published."))
    else:
        out.append(_f("subprocessors", "condition", "Subprocessor list is not published.",
                      "obtain the list before rollout"))

    bad = [r_ for r_ in sc["rows"] if r_["risk"] in ("restricted", "unknown")]
    if bad:
        names = ", ".join(r_["scope"] for r_ in bad)
        fixable = all(r_["narrower"] for r_ in bad if r_["risk"] == "restricted")
        if fixable and all(r_["risk"] == "restricted" for r_ in bad):
            out.append(_f("oauth-scopes", "condition", f"Restricted scopes requested: {names}.",
                          "grant " + ", ".join(r_["narrower"] for r_ in bad) + " instead"))
        else:
            out.append(_f("oauth-scopes", "fail", f"Restricted scopes without a safe alternative: {names}."))
    else:
        out.append(_f("oauth-scopes", "pass", f"Highest scope risk: {top}."))

    st = {f["status"] for f in out}
    decision = ("reject" if "fail" in st else "needs_info" if "needs_info" in st
                else "approve_with_conditions" if "condition" in st else "approve")
    return {"findings": out, "decision": decision, "scopes": sc}


def _days(n: int) -> str:
    return "indefinitely" if n >= 9999 else "0 days (deleted at once)" if n == 0 else f"{n} days"
