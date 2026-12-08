"""SAML assertion and OIDC ID token checks against what the service provider expects.

Signatures are checked for presence, algorithm and key id only: the demo holds no real keys.
"""
import base64
import json
import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta

NOW = datetime(2026, 12, 8, 10, 0, 0, tzinfo=UTC)
SKEW = timedelta(seconds=120)
NS = {"saml": "urn:oasis:names:tc:SAML:2.0:assertion", "ds": "http://www.w3.org/2000/09/xmldsig#"}
KNOWN_KIDS = {"k-2026-11", "k-2026-09"}

SAML_EXPECT = {"issuer": "https://idp.example.test/saml/main", "audience": "https://aws.example.test/saml/sp",
               "acs": "https://aws.example.test/saml/acs", "nameid_format": "urn:oasis:names:tc:SAML:2.0:nameid-format:persistent",
               "attrs": ["groups"]}
OIDC_EXPECT = {"issuer": "https://idp.example.test/oauth2/main", "audience": "0oa-github-client", "nonce": "n-7f3a",
               "scopes": ["openid", "profile", "groups"]}

CAUSES = {
    "audience": ("Audience mismatch", "The assertion is addressed to a different service provider entity id. Set the app's audience restriction to the SP entity id exactly."),
    "expired": ("Expired", "The token's validity window has passed. Check clock sync on the SP and the assertion lifetime; do not widen skew past a few minutes."),
    "not_yet_valid": ("Not yet valid", "The token starts in the future: the IdP clock or the SP clock is ahead."),
    "recipient": ("Recipient mismatch", "SubjectConfirmationData Recipient is not the SP's ACS URL. Fix the app's ACS URL in the IdP."),
    "unsigned": ("Unsigned", "No signature on the assertion. Enable assertion signing in the app; never accept unsigned assertions."),
    "alg_none": ("alg none", "The token is unsigned (alg none). Reject it; this is an attack pattern, not a configuration slip."),
    "nameid_format": ("NameID format", "The NameID is not in the persistent format the SP keys accounts on. Set the app's NameID format."),
    "issuer": ("Issuer mismatch", "The issuer differs from the configured one (a trailing slash or a different authorization server)."),
    "attribute": ("Missing attribute", "A required attribute or claim is not released. Add the attribute statement or claim mapping."),
    "nonce": ("Nonce missing or wrong", "The nonce does not match the authorization request: possible replay."),
    "kid": ("Unknown signing key", "The key id is not in the published key set. Fetch the JWKS again or check for a key rotation."),
    "scope": ("Scope missing", "A required scope was not granted. Check the app's allowed scopes and the authorization server access policy."),
}
PRIORITY = ["unsigned", "alg_none", "issuer", "audience", "recipient", "expired", "not_yet_valid", "nonce", "kid",
            "nameid_format", "scope", "attribute"]


def _t(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def saml_sample(**o) -> str:
    nb, na = o.get("not_before", NOW - timedelta(minutes=1)), o.get("not_on_or_after", NOW + timedelta(minutes=4))
    sig = "" if o.get("unsigned") else '<ds:Signature xmlns:ds="http://www.w3.org/2000/09/xmldsig#"><ds:SignatureValue>c2ln</ds:SignatureValue></ds:Signature>'
    attrs = "" if o.get("no_groups") else '<saml:AttributeStatement><saml:Attribute Name="groups"><saml:AttributeValue>eng-aws-dev</saml:AttributeValue></saml:Attribute></saml:AttributeStatement>'
    return (f'<saml:Assertion xmlns:saml="{NS["saml"]}" ID="_a1" IssueInstant="{_t(NOW)}">'
            f'<saml:Issuer>{o.get("issuer", SAML_EXPECT["issuer"])}</saml:Issuer>{sig}'
            f'<saml:Subject><saml:NameID Format="{o.get("fmt", SAML_EXPECT["nameid_format"])}">00u-tavi</saml:NameID>'
            f'<saml:SubjectConfirmation Method="urn:oasis:names:tc:SAML:2.0:cm:bearer">'
            f'<saml:SubjectConfirmationData Recipient="{o.get("recipient", SAML_EXPECT["acs"])}" NotOnOrAfter="{_t(na)}"/>'
            f'</saml:SubjectConfirmation></saml:Subject>'
            f'<saml:Conditions NotBefore="{_t(nb)}" NotOnOrAfter="{_t(na)}"><saml:AudienceRestriction>'
            f'<saml:Audience>{o.get("audience", SAML_EXPECT["audience"])}</saml:Audience></saml:AudienceRestriction></saml:Conditions>'
            f'{attrs}</saml:Assertion>')


def _b64(d: dict | bytes) -> str:
    raw = d if isinstance(d, bytes) else json.dumps(d, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def jwt_sample(**o) -> str:
    head = {"alg": o.get("alg", "RS256"), "kid": o.get("kid", "k-2026-11"), "typ": "JWT"}
    body = {"iss": o.get("iss", OIDC_EXPECT["issuer"]), "aud": o.get("aud", OIDC_EXPECT["audience"]),
            "sub": "00u-tavi", "iat": int((NOW - timedelta(minutes=2)).timestamp()),
            "exp": int(o.get("exp", NOW + timedelta(minutes=58)).timestamp()),
            "scp": o.get("scp", OIDC_EXPECT["scopes"])}
    if not o.get("no_nonce"):
        body["nonce"] = o.get("nonce", OIDC_EXPECT["nonce"])
    return f"{_b64(head)}.{_b64(body)}.{'' if head['alg'] == 'none' else 'c2ln'}"


SAMPLES = {
    "saml-ok": ("SAML: healthy login", "saml", saml_sample(), None),
    "saml-aud": ("SAML: 'invalid audience' after an app clone", "saml", saml_sample(audience="https://aws.example.test/saml/sp-copy"), "audience"),
    "saml-skew": ("SAML: login works for some users, expired for others", "saml",
                  saml_sample(not_before=NOW - timedelta(minutes=9), not_on_or_after=NOW - timedelta(minutes=5)), "expired"),
    "saml-acs": ("SAML: redirects to the wrong ACS", "saml", saml_sample(recipient="https://aws.example.test/saml/acs-old"), "recipient"),
    "saml-unsigned": ("SAML: signing switched off in a console edit", "saml", saml_sample(unsigned=True), "unsigned"),
    "saml-nameid": ("SAML: duplicate accounts created in the app", "saml",
                    saml_sample(fmt="urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress"), "nameid_format"),
    "saml-groups": ("SAML: user lands with no permissions", "saml", saml_sample(no_groups=True), "attribute"),
    "oidc-ok": ("OIDC: healthy login", "oidc", jwt_sample(), None),
    "oidc-none": ("OIDC: token with alg none", "oidc", jwt_sample(alg="none"), "alg_none"),
    "oidc-iss": ("OIDC: issuer with a trailing slash", "oidc", jwt_sample(iss=OIDC_EXPECT["issuer"] + "/"), "issuer"),
    "oidc-aud": ("OIDC: token minted for another client", "oidc", jwt_sample(aud="0oa-other-client"), "audience"),
    "oidc-exp": ("OIDC: expired ID token", "oidc", jwt_sample(exp=NOW - timedelta(minutes=3)), "expired"),
    "oidc-nonce": ("OIDC: replayed token (nonce mismatch)", "oidc", jwt_sample(nonce="n-old"), "nonce"),
    "oidc-kid": ("OIDC: signing key not in the key set", "oidc", jwt_sample(kid="k-2025-02"), "kid"),
    "oidc-scope": ("OIDC: groups claim not granted", "oidc", jwt_sample(scp=["openid", "profile"]), "scope"),
}


def _chk(code: str, name: str, ok: bool, detail: str) -> dict:
    return {"code": code, "name": name, "ok": ok, "detail": detail}


def check_saml(xml: str) -> list[dict]:
    if len(xml) > 8000 or "<!DOCTYPE" in xml or "<!ENTITY" in xml:
        raise ValueError("assertion rejected: too large or contains a DOCTYPE")
    try:
        root = ET.fromstring(xml)  # noqa: S314 - DOCTYPE and size rejected above
    except ET.ParseError as e:
        raise ValueError(f"not well-formed XML: {e}") from e
    q = lambda p: root.find(p, NS)  # noqa: E731
    cond, scd = q("saml:Conditions"), q(".//saml:SubjectConfirmationData")
    nid = q(".//saml:NameID")
    iss = (q("saml:Issuer").text if q("saml:Issuer") is not None else "")
    aud = (q(".//saml:Audience").text if q(".//saml:Audience") is not None else "")
    nb = datetime.fromisoformat(cond.get("NotBefore").replace("Z", "+00:00")) if cond is not None else NOW
    na = datetime.fromisoformat(cond.get("NotOnOrAfter").replace("Z", "+00:00")) if cond is not None else NOW
    names = [a.get("Name") for a in root.findall(".//saml:Attribute", NS)]
    return [
        _chk("unsigned", "Signature present", q("ds:Signature") is not None, "ds:Signature element " + ("found" if q("ds:Signature") is not None else "missing")),
        _chk("issuer", "Issuer", iss == SAML_EXPECT["issuer"], f"got {iss}"),
        _chk("audience", "Audience", aud == SAML_EXPECT["audience"], f"got {aud}; expected {SAML_EXPECT['audience']}"),
        _chk("recipient", "Recipient (ACS)", scd is not None and scd.get("Recipient") == SAML_EXPECT["acs"],
             f"got {scd.get('Recipient') if scd is not None else None}; expected {SAML_EXPECT['acs']}"),
        _chk("expired", "Not expired", na + SKEW >= NOW, f"NotOnOrAfter {_t(na)}, now {_t(NOW)}, skew {int(SKEW.total_seconds())} s"),
        _chk("not_yet_valid", "Already valid", nb <= NOW + SKEW, f"NotBefore {_t(nb)}"),
        _chk("nameid_format", "NameID format", nid is not None and nid.get("Format") == SAML_EXPECT["nameid_format"],
             f"got {nid.get('Format') if nid is not None else None}"),
        _chk("attribute", "Required attributes", all(a in names for a in SAML_EXPECT["attrs"]), f"released {names}"),
    ]


def check_jwt(token: str) -> list[dict]:
    parts = token.strip().split(".")
    if len(parts) != 3 or len(token) > 4000:
        raise ValueError("not a compact JWT (three dot-separated parts)")
    try:
        dec = lambda s: json.loads(base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)))  # noqa: E731
        head, body = dec(parts[0]), dec(parts[1])
    except (ValueError, json.JSONDecodeError) as e:
        raise ValueError("header or payload is not base64url JSON") from e
    exp = datetime.fromtimestamp(body.get("exp", 0), UTC)
    aud = body.get("aud")
    scopes = body.get("scp", [])
    return [
        _chk("alg_none", "Signed", head.get("alg") not in ("none", "None", None) and bool(parts[2]), f"alg {head.get('alg')}"),
        _chk("issuer", "Issuer", body.get("iss") == OIDC_EXPECT["issuer"], f"got {body.get('iss')}"),
        _chk("audience", "Audience", aud == OIDC_EXPECT["audience"] or (isinstance(aud, list) and OIDC_EXPECT["audience"] in aud), f"got {aud}"),
        _chk("expired", "Not expired", exp + SKEW >= NOW, f"exp {_t(exp)}, now {_t(NOW)}"),
        _chk("nonce", "Nonce", body.get("nonce") == OIDC_EXPECT["nonce"], f"got {body.get('nonce')}"),
        _chk("kid", "Signing key known", head.get("kid") in KNOWN_KIDS, f"kid {head.get('kid')}"),
        _chk("scope", "Required scopes", all(s in scopes for s in OIDC_EXPECT["scopes"]), f"granted {scopes}"),
    ]


def diagnose(kind: str, raw: str) -> dict:
    checks = check_saml(raw) if kind == "saml" else check_jwt(raw)
    failed = [c["code"] for c in checks if not c["ok"]]
    cause = next((c for c in PRIORITY if c in failed), None)
    out = {"kind": kind, "checks": checks, "failed": failed, "cause": cause}
    if cause:
        out |= {"cause_title": CAUSES[cause][0], "fix": CAUSES[cause][1]}
    return out


def naive(kind: str, raw: str) -> str | None:
    """Baseline: only the validity window is looked at."""
    d = diagnose(kind, raw)
    return "expired" if "expired" in d["failed"] else None
