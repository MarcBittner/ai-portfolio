"""Conditional Access what-if: evaluate a proposed policy against recorded sign-ins, and render it as code."""

import hashlib
import json

from .data import TRUSTED, accounts

PHISHING_RESISTANT = "00000000-0000-0000-0000-000000000004"
MFA_METHODS = {"sms", "authenticator", "security key"}

CHANGES = {
    "compliant-device": {
        "title": "Require a compliant device for all staff",
        "slug": "require_compliant_device",
        "include": "all-staff",
        "grant": "compliantDevice",
        "clients": ["browser", "mobileAppsAndDesktopClients"],
    },
    "block-legacy": {
        "title": "Block legacy authentication",
        "slug": "block_legacy_auth",
        "include": "all-staff",
        "grant": "block",
        "clients": ["exchangeActiveSync", "other"],
    },
    "admin-keys": {
        "title": "Require a security key for admins",
        "slug": "require_phishing_resistant_admins",
        "include": "admins",
        "grant": "phishingResistant",
        "clients": ["all"],
    },
}
RINGS = {"pilot": "Pilot: IT engineers only", "all": "Everyone in scope"}
EXCLUSIONS = {"emergency-access": "Emergency access accounts", "service-accounts": "Unattended service accounts"}


def policy(change: str, ring: str, exclude: list[str]) -> dict:
    c = CHANGES[change]
    include = "it-engineers" if ring == "pilot" else c["include"]
    return {"change": change, "ring": ring, "include": include, "exclude": sorted(set(exclude) & set(EXCLUSIONS))}


def digest(p: dict) -> str:
    return hashlib.sha256(json.dumps(p, sort_keys=True).encode()).hexdigest()[:12]


def _outcome(grant: str, a: dict) -> tuple[str, str]:
    """(blocked|prompted|passes, reason) for one account's usual sign-in."""
    if grant == "block":
        if a["client"] == "legacy":
            return "blocked", "signs in with legacy authentication"
        return "passes", ""
    if grant == "compliantDevice":
        if a["device"] == "Managed laptop":
            return "passes", ""
        if a["device"] == "Unknown":
            return "blocked", "device state unknown, counted as not compliant"
        return "blocked", f"{a['device'].lower()} is not marked compliant in Intune"
    if a["method"] == "security key":
        return "passes", ""
    if a["method"] in MFA_METHODS:
        return "blocked", f"has {a['method']} only, no security key"
    return "blocked", "no multifactor method registered"


def what_if(p: dict) -> dict:
    c = CHANGES[p["change"]]
    in_scope, skipped, hits = [], 0, []
    for a in accounts():
        if p["include"] not in a["groups"]:
            continue
        if set(p["exclude"]) & set(a["groups"]):
            skipped += 1
            continue
        in_scope.append(a)
        result, reason = _outcome(c["grant"], a)
        if result == "blocked":
            hits.append({"id": a["id"], "who": a["name"], "site": a["site"], "kind": a["kind"],
                         "location": a["location"], "trusted": a["location"] in TRUSTED, "reason": reason})

    stops = []
    emergency = [a for a in in_scope if a["kind"] == "emergency"]
    if emergency:
        stops.append(f"{len(emergency)} emergency access accounts are inside the policy. Exclude them.")
    workload = [h for h in hits if h["kind"] == "workload"]
    if workload:
        stops.append(f"{len(workload)} unattended job(s) would stop: " + ", ".join(h["id"] for h in workload) + ".")
    clinical = [h for h in hits if h["site"] in ("Northside clinic", "Harbor clinic", "Street outreach")]
    if clinical:
        stops.append(f"{len(clinical)} clinic and outreach sign-ins would be refused during patient care.")
    others = [h for h in hits if h["kind"] == "person" and h not in clinical]
    if others:
        stops.append(f"{len(others)} other staff would be refused.")

    by_reason: dict[str, int] = {}
    for h in hits:
        by_reason[h["reason"]] = by_reason.get(h["reason"], 0) + 1
    return {
        "policy": p, "digest": digest(p), "title": c["title"], "ring": RINGS[p["ring"]],
        "in_scope": len(in_scope), "excluded": skipped, "blocked": len(hits), "hits": hits,
        "by_reason": sorted(by_reason.items(), key=lambda kv: -kv[1]),
        "verdict": "BLOCKED" if stops else "SAFE TO ENFORCE",
        "stops": stops,
    }


def graph_request(p: dict, state: str) -> dict:
    c = CHANGES[p["change"]]
    grant: dict = {"operator": "OR"}
    if c["grant"] == "phishingResistant":
        grant["authenticationStrength"] = {"id": PHISHING_RESISTANT}
    else:
        grant["builtInControls"] = [c["grant"]]
    return {
        "method": "POST",
        "url": "https://graph.microsoft.com/v1.0/identity/conditionalAccess/policies",
        "body": {
            "displayName": f"{c['title']} ({p['ring']})",
            "state": state,
            "conditions": {
                "clientAppTypes": c["clients"],
                "applications": {"includeApplications": ["All"]},
                "users": {"includeGroups": [f"<object id of {p['include']}>"],
                          "excludeGroups": [f"<object id of {g}>" for g in p["exclude"]]},
            },
            "grantControls": grant,
        },
    }


def terraform(p: dict, state: str) -> str:
    c = CHANGES[p["change"]]

    def var(group: str) -> str:
        return "var.group_ids[\"" + group + "\"]"

    if c["grant"] == "phishingResistant":
        key = "authentication_strength_policy_id"
        value = f'"/policies/authenticationStrengthPolicies/{PHISHING_RESISTANT}"'
    else:
        key, value = "built_in_controls", f'["{c["grant"]}"]'
    clients = ", ".join(f'"{x}"' for x in c["clients"])
    excluded = ", ".join(var(g) for g in p["exclude"])
    return f'''resource "azuread_conditional_access_policy" "{c["slug"]}" {{
  display_name = "{c["title"]} ({p["ring"]})"
  state        = "{state}"

  conditions {{
    client_app_types = [{clients}]

    applications {{
      included_applications = ["All"]
    }}

    users {{
      included_groups = [{var(p["include"])}]
      excluded_groups = [{excluded}]
    }}
  }}

  grant_controls {{
    {"operator".ljust(len(key))} = "OR"
    {key} = {value}
  }}
}}
'''
