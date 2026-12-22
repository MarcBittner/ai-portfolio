"""Sign-in checks for the web applications and portals federated to the identity provider."""

from .directory import TODAY

APPS = [
    {"name": "Staff portal", "protocol": "OIDC", "mfa_policy": True, "external": False,
     "redirect_uris": ["https://portal.example.org/signin"], "implicit_flow": False, "credential_expires": 210},
    {"name": "Partner document exchange", "protocol": "SAML", "mfa_policy": False, "external": True,
     "redirect_uris": ["https://exchange.example.org/acs"], "implicit_flow": False, "credential_expires": 160},
    {"name": "Service desk", "protocol": "SAML", "mfa_policy": True, "external": False,
     "redirect_uris": ["https://desk.example.org/acs"], "implicit_flow": False, "credential_expires": 12},
    {"name": "Programme reporting", "protocol": "OIDC", "mfa_policy": True, "external": False,
     "redirect_uris": ["https://*.example.org/callback"], "implicit_flow": True, "credential_expires": 95},
    {"name": "AWS access portal", "protocol": "SAML", "mfa_policy": True, "external": False,
     "redirect_uris": ["https://signin.example.org/saml"], "implicit_flow": False, "credential_expires": 300},
]


def findings(app: dict) -> list[dict]:
    out = []

    def add(severity: str, problem: str, fix: str) -> None:
        out.append({"severity": severity, "problem": problem, "fix": fix})

    if not app["mfa_policy"]:
        who = " and it is open to external users" if app["external"] else ""
        add("high", f"No conditional access policy requires MFA{who}.",
            "Add the app to a conditional access policy with a require-MFA grant; run it report-only first.")
    if app["credential_expires"] <= 30:
        kind = "SAML signing certificate" if app["protocol"] == "SAML" else "client secret"
        add("high", f"The {kind} expires in {app['credential_expires']} days.",
            "Add the new credential, update the application, then retire the old one.")
    if any("*" in uri for uri in app["redirect_uris"]):
        add("high", "A redirect address contains a wildcard.", "Register each exact address.")
    if app["implicit_flow"]:
        add("medium", "The implicit grant is enabled.", "Move to authorization code flow with PKCE.")
    return out


def report() -> list[dict]:
    return [{**a, "findings": findings(a), "checked": TODAY.isoformat()} for a in APPS]
