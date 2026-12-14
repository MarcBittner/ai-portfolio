"""Application onboarding gate: an app request is checked against written identity standards."""

SAMPLES = {
    "payroll": {
        "title": "Payroll portal (SAML, Azure-hosted)",
        "app": {"name": "payroll-portal", "protocol": "SAML", "owner": "finance-it", "scim": True,
                "acs_urls": ["https://payroll.example.test/saml/acs"], "audience": "urn:payroll:prod",
                "signed_assertions": True, "tier": "restricted", "factors": ["webauthn"],
                "cloud": "azure", "workload_auth": "managed_identity", "ci_policy_check": True},
    },
    "notebook": {
        "title": "Data notebook (OIDC, implicit flow, wildcard redirect)",
        "app": {"name": "data-notebook", "protocol": "OIDC", "owner": None, "scim": False,
                "redirect_uris": ["https://*.notebook.example.test/cb", "http://localhost:8080/cb"],
                "flows": ["implicit", "authorization_code"], "client_type": "public", "pkce": False,
                "tier": "internal", "factors": ["push", "sms"], "cloud": "aws", "workload_auth": "iam_user_key",
                "ci_policy_check": False},
    },
    "batch": {
        "title": "Batch runner on Kubernetes (static Azure secret)",
        "app": {"name": "batch-runner", "protocol": "OIDC", "owner": "platform", "scim": False,
                "scim_exempt": "service workload, no human users", "redirect_uris": ["https://batch.example.test/cb"],
                "flows": ["client_credentials"], "client_type": "confidential", "pkce": False,
                "tier": "internal", "factors": ["webauthn"], "cloud": "azure", "workload_auth": "client_secret",
                "secret_age_days": 211, "k8s": True, "ci_policy_check": True},
    },
}

PHISH_RESISTANT = {"webauthn"}
WORKLOAD_OK = {"managed_identity", "federated_oidc", "workload_identity"}


def _chk(cid, name, ok, detail, sev="high"):
    return {"id": cid, "name": name, "ok": ok, "detail": detail, "severity": sev}


def check(app: dict) -> dict:
    c = []
    proto = app.get("protocol")
    if proto == "SAML":
        c.append(_chk("S1", "Assertions signed", bool(app.get("signed_assertions")), "signed" if app.get("signed_assertions") else "assertion signing is off"))
        c.append(_chk("S2", "Audience restriction set", bool(app.get("audience")), app.get("audience") or "no audience: any service provider could replay it"))
        bad = [u for u in app.get("acs_urls", []) if not u.startswith("https://") or "*" in u]
        c.append(_chk("S3", "ACS URLs are exact https", not bad and bool(app.get("acs_urls")), ", ".join(bad) or "exact https endpoints"))
    elif proto == "OIDC":
        uris = app.get("redirect_uris", [])
        bad = [u for u in uris if "*" in u or (u.startswith("http://") and "localhost" not in u)]
        local = [u for u in uris if u.startswith("http://localhost")]
        c.append(_chk("O1", "Redirect URIs exact and https", not bad and not local and bool(uris), ", ".join(bad + local) or "exact https URIs"))
        c.append(_chk("O2", "No implicit flow", "implicit" not in app.get("flows", []), "implicit flow enabled" if "implicit" in app.get("flows", []) else "code or client credentials only"))
        public = app.get("client_type") == "public"
        c.append(_chk("O3", "Public clients use PKCE", (not public) or bool(app.get("pkce")), "public client without PKCE" if public and not app.get("pkce") else "ok"))
    else:
        c.append(_chk("P1", "Protocol is SAML or OIDC", False, f"'{proto}' is not an approved protocol"))
    c.append(_chk("A1", "Named owner", bool(app.get("owner")), app.get("owner") or "no owner: nobody to certify access"))
    scim_ok = bool(app.get("scim")) or bool(app.get("scim_exempt"))
    c.append(_chk("A2", "Provisioning or a written exemption", scim_ok, "SCIM on" if app.get("scim") else app.get("scim_exempt") or "no SCIM and no exemption: leavers keep access", "medium"))
    strict = app.get("tier") == "restricted"
    weak = [f for f in app.get("factors", []) if f not in PHISH_RESISTANT]
    c.append(_chk("A3", "Factors fit the tier", not (strict and weak), f"restricted tier allows {', '.join(weak)}" if strict and weak else "ok", "medium"))
    if not strict and "sms" in app.get("factors", []):
        c.append(_chk("A4", "No SMS factor", False, "SMS is outside policy for every tier", "medium"))
    wa = app.get("workload_auth")
    c.append(_chk("C1", "Cloud workload uses federated identity", wa in WORKLOAD_OK or wa is None,
                  f"{app.get('cloud', 'cloud')} workload uses {wa}; use managed or federated identity" if wa not in WORKLOAD_OK and wa else "managed or federated identity"))
    age = app.get("secret_age_days")
    if age is not None:
        c.append(_chk("C2", "Client secret under 90 days", age <= 90, f"secret is {age} days old"))
    if app.get("k8s"):
        c.append(_chk("K1", "Kubernetes service account federated", wa in WORKLOAD_OK, "bind the service account to the cloud identity by OIDC issuer; no secret in the pod" if wa not in WORKLOAD_OK else "federated"))
    c.append(_chk("D1", "CI policy check on the app config", bool(app.get("ci_policy_check")), "config is linted in the pipeline" if app.get("ci_policy_check") else "no CI gate on the app definition"))
    failed = [x for x in c if not x["ok"]]
    high = [x for x in failed if x["severity"] == "high"]
    verdict = "block" if high else "changes" if failed else "approve"
    return {"app": app["name"], "verdict": verdict, "checks": c, "failed": [x["id"] for x in failed],
            "okta_app": okta_app(app), "terraform": terraform(app), "splunk": splunk(app)}


def okta_app(app: dict) -> dict:
    base = {"label": app["name"], "signOnMode": "SAML_2_0" if app.get("protocol") == "SAML" else "OPENID_CONNECT",
            "profile": {"owner": app.get("owner") or "UNASSIGNED"}}
    if app.get("protocol") == "OIDC":
        base["settings"] = {"oauthClient": {"redirect_uris": app.get("redirect_uris", []),
                                            "grant_types": [f for f in app.get("flows", []) if f != "implicit"],
                                            "pkce_required": app.get("client_type") == "public"}}
    return base


def terraform(app: dict) -> str:
    n = app["name"].replace("-", "_")
    kind = "okta_app_saml" if app.get("protocol") == "SAML" else "okta_app_oauth"
    return (f'resource "{kind}" "{n}" {{\n  label = "{app["name"]}"\n  # owner: {app.get("owner") or "UNASSIGNED"}\n}}\n'
            f'resource "okta_app_signon_policy_rule" "{n}_mfa" {{\n  factor_mode = "2FA"\n'
            f'  constraints = [jsonencode({{ possession = {{ phishingResistant = {"true" if app.get("tier") == "restricted" else "false"} }} }})]\n}}\n')


def splunk(app: dict) -> str:
    return (f'index=okta sourcetype="OktaIM2:log" target{{}}.displayName="{app["name"]}" eventType="user.authentication.sso" outcome.result=FAILURE\n'
            "| bin _time span=10m | stats count dc(client.ipAddress) as ips by _time, actor.alternateId\n"
            "| where count>=8 OR ips>=4")
