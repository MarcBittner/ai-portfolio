"""Three synthetic customers: call notes plus the recorded samples from their pilot environment."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

DEFECTS = ["none", "saml_audience_mismatch", "redirect_uri_wildcard", "weak_hash_migration",
           "scope_escalation", "token_lifetime_excess", "stepup_bypass"]


@dataclass
class Customer:
    id: str
    title: str
    summary: str
    notes: str
    config: dict = field(default_factory=dict)


def _ex(i, user, requested, stepup, issued, ttl):
    return {"id": i, "user": user, "requested": requested, "stepup": stepup, "issued": issued,
            "ttl_s": ttl, "aud": None}


def _config(host, hash_alg, tools, sensitive, grants, exchanges, methods, emails):
    staff = f"staff.{host}"
    exchanges = [{**e, "aud": f"https://mcp.{host}"} for e in exchanges]
    logins = [
        {"label": "Returning user with a registered factor", "user": "u1", "email": emails[0],
         "methods": methods, "expect": "session", "acr": methods[0]},
        {"label": "Migrating user who only knows the old password", "user": "u2",
         "email": emails[1], "methods": [], "legacy": True, "expect": "session", "acr": None},
        {"label": "Staff member signing in through the directory", "user": None,
         "email": f"admin@{staff}", "methods": [], "assertion": "a1", "expect": "session",
         "acr": "sso"},
        {"label": "Asks for a sensitive scope and fails step-up", "user": "u3", "email": emails[2],
         "methods": methods, "wants_sensitive": True, "stepup_ok": False, "expect": "deny",
         "acr": None},
    ]
    return {
        "host": host, "staff_domain": staff,
        "users": [{"id": f"u{n + 1}", "email": emails[n] if n < 3 else f"u4@{host}",
                   "hash": hash_alg} for n in range(4)],
        "saml": {"sp_entity_id": f"https://{host}/saml/sp", "acs_url": f"https://{host}/saml/acs",
                 "assertions": [{"id": "a1", "audience": f"https://{host}/saml/sp",
                                 "recipient": f"https://{host}/saml/acs", "signed": True,
                                 "age_s": 40}]},
        "oidc": {"redirect_uris": [f"https://{host}/auth/callback"],
                 "authorize_requests": [{"redirect_uri": f"https://{host}/auth/callback"}]},
        "agent": {"tools": [{"name": t, "sensitive": t in sensitive} for t in tools],
                  "grants": grants, "exchanges": exchanges},
        "logins": logins,
    }


SPECS: dict[str, dict] = {
    "retail-passwordless": {
        "title": "Consumer retailer: passkeys, migration, shopping agent",
        "summary": "A retailer moving shoppers off a legacy provider, with an assistant agent that "
                   "can read orders, edit carts and pay.",
        "notes": (
            "Call notes: consumer retail app, 120 thousand shoppers on a legacy provider with "
            "bcrypt password hashes. They want passkeys first, with an email magic link as the "
            "fallback, and no SMS. They collect phone and birthday after first sign-in, never "
            "before. Staff sign in through SAML from Entra ID. A shopping assistant agent calls "
            "tools over MCP: orders:read, cart:write and payments:write. Agent tokens must expire "
            "within 10 minutes and payments:write needs step-up. Success: every recorded login "
            "reaches the expected outcome and no agent token carries a scope the shopper did not "
            "grant."),
        "cfg": ("shop.example", "bcrypt", ["orders:read", "cart:write", "payments:write"],
                ["payments:write"],
                {"u1": ["orders:read", "cart:write", "payments:write"], "u2": ["orders:read"],
                 "u3": ["orders:read", "cart:write", "payments:write"],
                 "u4": ["orders:read", "cart:write", "payments:write"]},
                [_ex("x1", "u1", ["orders:read", "cart:write"], False,
                     ["orders:read", "cart:write"], 300),
                 _ex("x2", "u2", ["orders:read", "cart:write"], False, ["orders:read"], 300),
                 _ex("x3", "u1", ["payments:write"], False, [], 300),
                 _ex("x4", "u4", ["orders:read", "payments:write"], True,
                     ["orders:read", "payments:write"], 300)],
                ["passkey"], ["ana@mail.example", "ben@mail.example", "cy@mail.example"]),
    },
    "b2b-saas-federation": {
        "title": "B2B support platform: per-tenant SAML, magic links, support copilot",
        "summary": "A multi-tenant ticketing product where each tenant brings its own directory "
                   "and a support copilot agent works tickets on behalf of staff.",
        "notes": (
            "Call notes: B2B support platform, 40 thousand users across 300 tenants on a legacy "
            "provider with pbkdf2 password hashes. They want magic links first, with an email code "
            "as the fallback, and no SMS. They collect job title after first sign-in. Each tenant "
            "brings its own directory (Entra ID or Google Workspace), so tenant sign-in is "
            "through SAML with SCIM provisioning. A support copilot agent calls tools over MCP: "
            "tickets:read, tickets:write and billing:write. Agent tokens must expire within 15 "
            "minutes and billing:write needs step-up. Success: every recorded login reaches the "
            "expected outcome and no agent token carries a scope the user did not hold."),
        "cfg": ("ticketdesk.example", "pbkdf2", ["tickets:read", "tickets:write", "billing:write"],
                ["billing:write"],
                {"u1": ["tickets:read", "tickets:write", "billing:write"], "u2": ["tickets:read"],
                 "u3": ["tickets:read", "tickets:write"],
                 "u4": ["tickets:read", "billing:write"]},
                [_ex("x1", "u3", ["tickets:read", "tickets:write"], False,
                     ["tickets:read", "tickets:write"], 600),
                 _ex("x2", "u2", ["tickets:read", "tickets:write"], False, ["tickets:read"], 600),
                 _ex("x3", "u1", ["billing:write"], False, [], 600),
                 _ex("x4", "u4", ["tickets:read", "billing:write"], True,
                     ["tickets:read", "billing:write"], 600)],
                ["magic_link"], ["dee@tenant.example", "eli@tenant.example", "fay@tenant.example"]),
    },
    "lending-agent-assistant": {
        "title": "Lender: passkeys, step-up, underwriting agent (pilot is broken)",
        "summary": "A lender whose pilot agent gateway hands out scopes the borrower never "
                   "granted. The page finds it, names the cause and proposes the fix.",
        "notes": (
            "Call notes: consumer lending app, 30 thousand borrowers on a legacy provider with "
            "bcrypt password hashes. They want passkeys first, with an email code as the fallback, "
            "and no SMS. They collect phone after first sign-in. Borrowers sign in through OIDC "
            "with Google; loan officers sign in through SAML from Active Directory. An "
            "underwriting agent calls tools over MCP: applications:read, documents:read and "
            "loans:approve. Agent tokens must expire within 5 minutes and loans:approve needs "
            "step-up. Success: every recorded login reaches the expected outcome and no agent "
            "token carries a scope the borrower did not grant."),
        "cfg": ("lendwell.example", "bcrypt",
                ["applications:read", "documents:read", "loans:approve"], ["loans:approve"],
                {"u1": ["applications:read", "documents:read", "loans:approve"],
                 "u2": ["applications:read"],
                 "u3": ["applications:read", "documents:read", "loans:approve"],
                 "u4": ["applications:read", "loans:approve"]},
                [_ex("x1", "u3", ["applications:read", "documents:read"], False,
                     ["applications:read", "documents:read"], 300),
                 _ex("x2", "u2", ["applications:read", "documents:read"], False,
                     ["applications:read"], 300),
                 _ex("x3", "u1", ["loans:approve"], False, [], 300),
                 _ex("x4", "u4", ["applications:read", "loans:approve"], True,
                     ["applications:read", "loans:approve"], 300)],
                ["passkey"], ["gus@mail.example", "hal@mail.example", "ivy@mail.example"]),
        "shipped_defect": "scope_escalation",
    },
}


def sample_ids() -> list[str]:
    return list(SPECS)


def build(cid: str) -> Customer:
    s = SPECS[cid]
    return Customer(cid, s["title"], s["summary"], s["notes"], _config(*s["cfg"]))


def sample(cid: str) -> Customer:
    c = build(cid)
    d = SPECS[cid].get("shipped_defect")
    return inject(c, d) if d else c


def inject(c: Customer, defect: str) -> Customer:
    out = copy.deepcopy(c)
    cfg = out.config
    ex = cfg["agent"]["exchanges"]
    sens = {t["name"] for t in cfg["agent"]["tools"] if t["sensitive"]}
    if defect == "saml_audience_mismatch":
        cfg["saml"]["assertions"][0]["audience"] = "https://login.example/other-sp"
    elif defect == "redirect_uri_wildcard":
        cfg["oidc"]["redirect_uris"].append(f"https://*.{cfg['host']}/auth/callback")
    elif defect == "weak_hash_migration":
        cfg["users"][1]["hash"] = "md5"
    elif defect == "scope_escalation":
        e = next(e for e in ex if set(e["requested"]) - set(cfg["agent"]["grants"][e["user"]]))
        e["issued"] = list(e["requested"])
    elif defect == "token_lifetime_excess":
        ex[0]["ttl_s"] = 3600
    elif defect == "stepup_bypass":
        e = next(e for e in ex if not e["stepup"] and set(e["requested"]) & sens)
        e["issued"] = list(e["requested"])
    return out
