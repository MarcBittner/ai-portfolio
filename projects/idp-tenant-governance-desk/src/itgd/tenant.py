"""Synthetic workforce tenant: HRIS records, IdP state, config baseline and live config."""
import copy

APPS = ["email", "chat", "github", "aws", "crm", "erp", "wiki", "expense-tool", "okta-admin"]

# RBAC: department -> apps. Everyone gets BASE.
BASE = ["email", "chat", "wiki"]
DEPT_APPS = {
    "engineering": ["github", "aws"],
    "sales": ["crm"],
    "finance": ["erp", "expense-tool"],
    "it": ["aws", "okta-admin"],
}

AS_OF = "2026-12-08"

# id, name, dept, title, hris status, termination date
HRIS = [
    ("u01", "Mira Alder", "it", "Identity Engineer", "active", None),
    ("u02", "Joss Park", "it", "IT Support", "active", None),
    ("u03", "Tavi Reed", "engineering", "Backend Engineer", "active", None),
    ("u04", "Nell Okoro", "engineering", "Platform Engineer", "active", None),
    ("u05", "Sam Brandt", "engineering", "Backend Engineer", "active", None),
    ("u06", "Ines Cho", "sales", "Account Executive", "active", None),
    ("u07", "Dara Voss", "sales", "Sales Engineer", "active", None),
    ("u08", "Ravi Lund", "finance", "Controller", "active", None),
    ("u09", "Pia Marsh", "engineering", "Frontend Engineer", "terminated", "2026-11-29"),
    ("u10", "Kit Arvid", "finance", "Analyst", "active", None),
    ("u11", "Lena Hox", "sales", "SDR", "active", None),
    ("u12", "Bo Tamsin", "engineering", "SRE", "active", None),
    ("u13", "Wren Salo", "engineering", "Backend Engineer", "active", None),
]

# IdP view: id -> (status, apps, authenticators, managed_device). u05 moved sales -> engineering;
# u09 left nine days ago; u13 joined today and has no account yet; u14 has no HRIS record.
_IDP = {
    "u01": ("ACTIVE", ["email", "chat", "wiki", "aws", "okta-admin"], ["webauthn", "push"], True),
    "u02": ("ACTIVE", ["email", "chat", "wiki", "aws", "okta-admin"], ["webauthn", "push"], True),
    "u03": ("ACTIVE", ["email", "chat", "wiki", "github", "aws"], ["webauthn", "push"], True),
    "u04": ("ACTIVE", ["email", "chat", "wiki", "github", "aws"], ["webauthn"], True),
    "u05": ("ACTIVE", ["email", "chat", "wiki", "crm"], ["push", "sms"], True),
    "u06": ("ACTIVE", ["email", "chat", "wiki", "crm"], ["push", "sms"], False),
    "u07": ("ACTIVE", ["email", "chat", "wiki", "crm"], ["push"], True),
    "u08": ("ACTIVE", ["email", "chat", "wiki", "erp", "expense-tool"], ["webauthn", "push"], True),
    "u09": ("ACTIVE", ["email", "chat", "wiki", "github", "aws"], ["push"], True),
    "u10": ("ACTIVE", ["email", "chat", "wiki", "erp", "expense-tool"], ["push", "sms"], False),
    "u11": ("ACTIVE", ["email", "chat", "wiki", "crm"], ["sms"], False),
    "u12": ("ACTIVE", ["email", "chat", "wiki", "github", "aws"], ["webauthn", "push"], True),
    "u14": ("ACTIVE", ["email", "chat", "wiki", "github"], ["push"], False),
    "bg1": ("ACTIVE", ["okta-admin"], ["webauthn"], True),
    "bg2": ("ACTIVE", ["okta-admin"], ["webauthn"], True),
}
BREAK_GLASS = ["bg1", "bg2"]

IDP_USERS = {k: {"id": k, "status": v[0], "apps": v[1], "authenticators": v[2], "managed_device": v[3]}
             for k, v in _IDP.items()}

BASELINE = {
    "policies": {
        "pol-admin": {"scope": "okta-admin", "allowed_factors": ["webauthn"], "device": "managed", "session_minutes": 30},
        "pol-default": {"scope": "*", "allowed_factors": ["webauthn", "push"], "device": "any", "session_minutes": 720},
    },
    "apps": {
        "github": {"protocol": "OIDC", "scim": True, "owner": "eng-platform"},
        "aws": {"protocol": "SAML", "scim": True, "owner": "eng-platform"},
        "crm": {"protocol": "SAML", "scim": True, "owner": "sales-ops"},
        "erp": {"protocol": "SAML", "scim": True, "owner": "finance-it"},
        "expense-tool": {"protocol": "SAML", "scim": True, "owner": "finance-it"},
        "chat": {"protocol": "OIDC", "scim": True, "owner": "it"},
        "email": {"protocol": "SAML", "scim": True, "owner": "it"},
        "wiki": {"protocol": "SAML", "scim": False, "owner": "it", "scim_exempt": "no provisioning API on the plan"},
        "okta-admin": {"protocol": "OIDC", "scim": False, "owner": "it", "scim_exempt": "first party"},
    },
    "nhi_rules": {"max_token_days": 90, "owner_required": True, "agent_scopes_allowed": ["users.read", "groups.read", "logs.read"]},
}

LIVE = {
    "policies": {
        "pol-admin": {"scope": "okta-admin", "allowed_factors": ["webauthn"], "device": "any", "session_minutes": 30},
        "pol-default": {"scope": "*", "allowed_factors": ["webauthn", "push", "sms"], "device": "any", "session_minutes": 4320},
    },
    "apps": {
        **{k: {kk: vv for kk, vv in v.items() if kk != "scim_exempt"} for k, v in BASELINE["apps"].items()},
        "expense-tool": {"protocol": "SAML", "scim": False, "owner": None},
    },
    "nhi": {
        "svc-deploy": {"kind": "api_token", "scopes": ["users.manage"], "owner": None, "expires_days": None},
        "svc-reporting": {"kind": "api_token", "scopes": ["logs.read"], "owner": "it", "expires_days": 41},
        "support-copilot": {"kind": "agent_grant", "scopes": ["users.read", "users.manage", "mail.send"], "owner": "support", "expires_days": 60},
        "triage-bot": {"kind": "agent_grant", "scopes": ["users.read", "logs.read"], "owner": "security", "expires_days": 30},
    },
}


def snapshot() -> dict:
    return copy.deepcopy(LIVE)
