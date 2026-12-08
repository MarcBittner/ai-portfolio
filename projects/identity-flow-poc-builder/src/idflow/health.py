"""Diagnosis of the customer's recorded pilot samples, the fixes, and the risk list."""

from __future__ import annotations

import copy

from idflow.corpus import Customer
from idflow.flow import SUPPORTED_HASHES, assertion_problems, exchange


def _bad_uri(u: str) -> bool:
    return "*" in u or not (u.startswith("https://") or u.startswith("http://localhost"))


def diagnose(c: Customer, pol: dict) -> list[dict]:
    cfg = c.config
    out: list[dict] = []
    bad = [(a["id"], p) for a in cfg["saml"]["assertions"]
           for p in assertion_problems(cfg["saml"], a)]
    if bad:
        out.append({"code": "saml_audience_mismatch", "title": "SAML assertion rejected",
                    "cause": "The audience on the recorded assertion is not the service provider "
                             "entity id this app registered, so every SAML login is refused.",
                    "evidence": [f"assertion {i}: {p}" for i, p in bad],
                    "fix": "Set the connection's audience to the registered entity id "
                           f"({cfg['saml']['sp_entity_id']})."})
    uris = [u for u in cfg["oidc"]["redirect_uris"] if _bad_uri(u)]
    if uris:
        out.append({"code": "redirect_uri_wildcard", "title": "Redirect URI is not an exact https URL",
                    "cause": "A wildcard or non-https redirect URI lets an attacker receive "
                             "authorization codes on a host the customer does not control.",
                    "evidence": uris,
                    "fix": "Register only the exact URIs seen in the recorded authorize requests."})
    weak = [u for u in cfg["users"] if u["hash"] not in SUPPORTED_HASHES and not u.get("reset_required")]
    if weak:
        out.append({"code": "weak_hash_migration", "title": "Some legacy hashes cannot be migrated",
                    "cause": "Lazy migration verifies the old hash at first sign-in. An unsalted or "
                             "fast hash is not accepted, so these users cannot sign in after cutover.",
                    "evidence": [f"user {u['id']}: {u['hash']}" for u in weak],
                    "fix": "Mark these users for a forced email reset instead of lazy migration."})
    esc, ttl, step = [], [], []
    for e in cfg["agent"]["exchanges"]:
        want = exchange(pol, cfg["agent"]["grants"], e["user"], e["requested"], e["stepup"])
        extra = [s for s in e["issued"] if s not in want["issued"]]
        for s in extra:
            held = s in cfg["agent"]["grants"].get(e["user"], []) and s in pol["tools"]
            if not held:
                esc.append(f"{e['id']}: {s} issued to {e['user']}, who does not hold it")
            else:
                step.append(f"{e['id']}: {s} issued without step-up")
        if e["ttl_s"] > pol["max_ttl_s"]:
            ttl.append(f"{e['id']}: lifetime {e['ttl_s']} s, limit {pol['max_ttl_s']} s")
    if esc:
        out.append({"code": "scope_escalation", "title": "Agent token carries scopes the user never granted",
                    "cause": "The token exchange hands the agent what it asked for instead of the "
                             "intersection of the request, the user's grants and the tool manifest.",
                    "evidence": esc,
                    "fix": "Compute issued scopes as request AND user grants AND manifest."})
    if ttl:
        out.append({"code": "token_lifetime_excess", "title": "Agent token lives too long",
                    "cause": "A lifetime above the agreed limit widens the window for a stolen "
                             "agent token.",
                    "evidence": ttl, "fix": f"Cap the lifetime at {pol['max_ttl_s']} s."})
    if step:
        out.append({"code": "stepup_bypass", "title": "Sensitive scope issued without step-up",
                    "cause": "The sensitive scope was issued although the session had not "
                             "completed the second factor.",
                    "evidence": step, "fix": "Require a completed step-up before a sensitive scope."})
    return out


def apply_fix(c: Customer, pol: dict, code: str) -> Customer:
    out = copy.deepcopy(c)
    cfg = out.config
    if code == "saml_audience_mismatch":
        for a in cfg["saml"]["assertions"]:
            a["audience"] = cfg["saml"]["sp_entity_id"]
            a["recipient"] = cfg["saml"]["acs_url"]
    elif code == "redirect_uri_wildcard":
        cfg["oidc"]["redirect_uris"] = sorted({r["redirect_uri"] for r in cfg["oidc"]["authorize_requests"]})
    elif code == "weak_hash_migration":
        for u in cfg["users"]:
            if u["hash"] not in SUPPORTED_HASHES:
                u["reset_required"] = True
    elif code in ("scope_escalation", "token_lifetime_excess", "stepup_bypass"):
        for e in cfg["agent"]["exchanges"]:
            r = exchange(pol, cfg["agent"]["grants"], e["user"], e["requested"], e["stepup"], e["ttl_s"])
            e["issued"], e["ttl_s"] = r["issued"], r["claims"]["expires_in"]
    return out


def risks(c: Customer, req: dict, pol: dict, findings: list[dict]) -> list[dict]:
    cfg = c.config
    out = []
    for f in findings:
        out.append({"level": "blocker", "text": f["title"], "source": "; ".join(f["evidence"][:2])})
    if req["users_k"] and req["legacy_hash"]:
        out.append({"level": "medium",
                    "text": f"{req['users_k']} thousand users migrate lazily at first sign-in; "
                            "users who never return stay on the old provider until a sunset date is agreed.",
                    "source": f"call notes: {req['users_k']} thousand users, {req['legacy_hash']} hashes"})
        sample = [u["hash"] for u in cfg["users"]]
        out.append({"level": "medium",
                    "text": f"The export sample has {sum(h in SUPPORTED_HASHES for h in sample)} of "
                            f"{len(sample)} rows on a migratable hash; profile the full export before cutover.",
                    "source": "recorded user export sample"})
    if req["excluded_factors"]:
        out.append({"level": "medium",
                    "text": "No SMS: account recovery must rely on the verified email link, so "
                            "mailbox takeover becomes the recovery risk.",
                    "source": "call notes: 'no SMS'"})
    out.append({"level": "high",
                "text": f"{', '.join(pol['sensitive'])} is sensitive: the agent gets it only after a "
                        f"completed {pol['stepup_factor']} step-up, and its token lives at most "
                        f"{req['agent_ttl_min']} minutes, so long agent tasks must re-exchange.",
                "source": "tool manifest and call notes"})
    if req["directory"]:
        out.append({"level": "low",
                    "text": f"Directory sign-in ({', '.join(req['directory'])}) is proven here with one "
                            "recorded assertion; group-to-role mapping is not covered by the sample.",
                    "source": "recorded SAML assertion sample"})
    return out
