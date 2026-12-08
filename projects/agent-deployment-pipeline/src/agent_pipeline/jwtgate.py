"""Claims-level token policy read from the repository's own auth module. Signatures are not verified here."""

from __future__ import annotations

import base64
import json
import re
from typing import Any

from .checks import Files, _algs, _decode

NOW = 1_768_478_400  # 2026-01-15T12:00:00Z, fixed so the demo is reproducible
ISSUER = "https://example.okta.com/oauth2/default"
AUDIENCE = "api://agent-app"


def _enc(d: dict[str, Any]) -> str:
    return base64.urlsafe_b64encode(json.dumps(d, separators=(",", ":")).encode()).rstrip(b"=").decode()


def _tok(header: dict[str, Any], **claims: Any) -> str:
    base = {"iss": ISSUER, "aud": AUDIENCE, "sub": "user-17", "iat": NOW - 60, "exp": NOW + 3000}
    return f"{_enc(header)}.{_enc({**base, **claims})}.sig-not-checked"


SAMPLES = {
    "valid": ("Valid RS256 token", _tok({"alg": "RS256", "kid": "k1"})),
    "expired": ("Expired token", _tok({"alg": "RS256", "kid": "k1"}, iat=NOW - 7200, exp=NOW - 3600)),
    "audience": ("Token for another API", _tok({"alg": "RS256", "kid": "k1"}, aud="api://billing")),
    "hs256": ("HS256-signed token", _tok({"alg": "HS256", "kid": "k1"})),
    "none": ("Unsigned token (alg none)", _tok({"alg": "none"})),
}


def policy(f: Files) -> dict[str, Any]:
    d = _decode(f)
    return {
        "algorithms": _algs(f) or [],
        "check_audience": "audience=" in d,
        "check_issuer": "issuer=" in d,
        "signature_checked": not re.search(r"verify_signature[\"']?\s*[:=]\s*False", d),
        "leeway": int((re.search(r"leeway=(\d+)", d) or [0, 0])[1]),
    }


def _decode_part(s: str) -> dict[str, Any]:
    return json.loads(base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)))


def evaluate(f: Files, token: str) -> dict[str, Any]:
    pol = policy(f)
    try:
        h, p, _ = token.split(".")
        head, claims = _decode_part(h), _decode_part(p)
    except (ValueError, json.JSONDecodeError):
        return {"accepted": False, "reasons": ["malformed token"], "policy": pol}
    why, risk = [], []
    alg = head.get("alg")
    if alg not in pol["algorithms"]:
        why.append(f"alg {alg} is not in the app's allowlist {pol['algorithms'] or 'none set'}")
    elif alg not in ("RS256", "RS384", "RS512", "ES256", "ES384", "ES512"):
        risk.append(f"alg {alg} is allowed by this app: an attacker can choose it (algorithm confusion)")
    if not pol["signature_checked"]:
        risk.append("this app does not verify the signature at all")
    if pol["check_issuer"] and claims.get("iss") != ISSUER:
        why.append("issuer mismatch")
    elif not pol["check_issuer"] and claims.get("iss") != ISSUER:
        risk.append("issuer is wrong but this app does not check it")
    if pol["check_audience"] and claims.get("aud") != AUDIENCE:
        why.append(f"audience {claims.get('aud')} is not this API")
    elif not pol["check_audience"] and claims.get("aud") != AUDIENCE:
        risk.append("audience is wrong but this app does not check it")
    if claims.get("exp", 0) + pol["leeway"] < NOW:
        why.append("token expired")
    return {"accepted": not why, "reasons": why, "risks": risk, "alg": alg, "policy": pol,
            "note": "Claims policy only; the signature would be checked against the Okta JWKS in the running app."}
