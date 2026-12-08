"""Deterministic validator: rules from the W3C VC Data Model 2.0, the Bitstring Status List,
ISO/IEC 18013-5 (mdoc) and OpenID4VCI, plus two agency policy rules. Each artefact is checked by
code; a model never decides a verdict."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

VC_CONTEXT = "https://www.w3.org/ns/credentials/v2"
ALLOWED_ALGS = {"ES256", "ES384", "EdDSA"}
ALLOWED_DIGESTS = {"SHA-256", "SHA-384", "SHA-512"}
SENSITIVE = {"ssn", "social_security_number", "national_id", "home_address"}
MDL_DOCTYPE = "org.iso.18013.5.1.mDL"
MDL_NS = "org.iso.18013.5.1"
MDL_MANDATORY = [
    "family_name", "given_name", "birth_date", "issue_date", "expiry_date", "issuing_country",
    "issuing_authority", "document_number", "portrait", "driving_privileges",
    "un_distinguishing_sign",
]
MAX_MSO_DAYS = 400


@dataclass(frozen=True)
class Rule:
    id: str
    artifact: str
    ref: str
    text: str


RULES: dict[str, Rule] = {r.id: r for r in [
    Rule("meta.https", "issuer_metadata", "OpenID4VCI 12.2", "credential_issuer must be an https URL"),
    Rule("offer.tx_code", "offer", "OpenID4VCI 3.5", "a pre-authorized_code grant must require a tx_code"),
    Rule("offer.config_known", "offer", "OpenID4VCI 4.1.1",
         "every offered credential configuration id must exist in the issuer metadata"),
    Rule("map.parse", "build", "agency policy", "every source record must map to a credential"),
    Rule("vc.context", "credential", "VCDM 2.0 4.3", "@context must start with the VCDM 2.0 context"),
    Rule("vc.type", "credential", "VCDM 2.0 4.4", "type must include VerifiableCredential"),
    Rule("vc.validity", "credential", "VCDM 2.0 4.9", "validFrom must be before validUntil"),
    Rule("vc.expiry", "credential", "agency policy", "a credential must carry validUntil"),
    Rule("vc.pii", "credential", "data minimisation", "no national id, address or SSN claim"),
    Rule("status.present", "credential", "Bitstring Status List 2.0",
         "credentialStatus needs a purpose, an index and an https list URL"),
    Rule("sig.alg", "credential", "VCDM 2.0 securing, ISO 18013-5 9.1.3",
         "signature algorithm must be ES256, ES384 or EdDSA"),
    Rule("key.cover", "credential", "agency policy",
         "the signing certificate must be valid until the credential expires"),
    Rule("mdoc.doctype", "credential", "ISO 18013-5 7.2.1", "docType must be org.iso.18013.5.1.mDL"),
    Rule("mdoc.digest", "credential", "ISO 18013-5 9.1.2.4", "digestAlgorithm must be SHA-256, 384 or 512"),
    Rule("mdoc.elements", "credential", "ISO 18013-5 7.2.1", "all mandatory mDL data elements present"),
    Rule("mdoc.age_over", "credential", "ISO 18013-5 7.2.5", "age_over_NN elements must be booleans"),
    Rule("mdoc.mso_validity", "credential", "agency policy",
         f"MSO validity must not exceed {MAX_MSO_DAYS} days"),
]}


def _v(rule: str, path: str, detail: str, ref: str = "") -> dict[str, str]:
    r = RULES[rule]
    return {"rule": rule, "ref": r.ref, "requirement": r.text, "path": path, "detail": detail,
            "ref_id": ref}


def _d(s: Any) -> date | None:
    try:
        return date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def check_metadata(meta: dict[str, Any]) -> list[dict[str, str]]:
    url = str(meta.get("credential_issuer", ""))
    if not url.startswith("https://"):
        return [_v("meta.https", "credential_issuer", f"got {url or 'nothing'}")]
    return []


def check_offer(offer: dict[str, Any], meta: dict[str, Any]) -> list[dict[str, str]]:
    out = []
    pre = offer.get("grants", {}).get("urn:ietf:params:oauth:grant-type:pre-authorized_code")
    if pre is not None and not pre.get("tx_code"):
        out.append(_v("offer.tx_code", "grants.pre-authorized_code", "tx_code missing"))
    known = set(meta.get("credential_configurations_supported", {}))
    for cid in offer.get("credential_configuration_ids", []):
        if cid not in known:
            out.append(_v("offer.config_known", "credential_configuration_ids", f"{cid} unknown"))
    return out


def check_status(status: Any, path: str, ref: str) -> list[dict[str, str]]:
    ok = (isinstance(status, dict) and status.get("statusPurpose")
          and str(status.get("statusListIndex", "")).isdigit()
          and str(status.get("statusListCredential", "")).startswith("https://"))
    return [] if ok else [_v("status.present", path, "missing or incomplete", ref)]


def check_vc(c: dict[str, Any], ref: str) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    ctx = c.get("@context")
    if not (isinstance(ctx, list) and ctx and ctx[0] == VC_CONTEXT):
        out.append(_v("vc.context", "@context", f"first entry is {ctx[0] if ctx else 'absent'}", ref))
    if "VerifiableCredential" not in (c.get("type") or []):
        out.append(_v("vc.type", "type", "VerifiableCredential absent", ref))
    vf, vu = _d(c.get("validFrom")), _d(c.get("validUntil"))
    if vu is None:
        out.append(_v("vc.expiry", "validUntil", "absent", ref))
    elif vf is None or vf >= vu:
        out.append(_v("vc.validity", "validFrom", f"validFrom {c.get('validFrom')} not before {vu}", ref))
    bad = sorted(set(c.get("credentialSubject", {})) & SENSITIVE)
    if bad:
        out.append(_v("vc.pii", "credentialSubject", f"claims {', '.join(bad)} are always disclosed", ref))
    out += check_status(c.get("credentialStatus"), "credentialStatus", ref)
    proof = c.get("proof") or {}
    if proof.get("alg") not in ALLOWED_ALGS:
        out.append(_v("sig.alg", "proof.alg", f"got {proof.get('alg')}", ref))
    na = _d(proof.get("certNotAfter"))
    if vu and (na is None or na < vu):
        out.append(_v("key.cover", "proof.certNotAfter",
                      f"certificate ends {proof.get('certNotAfter')}, credential ends {vu}", ref))
    return out


def check_mdoc(c: dict[str, Any], ref: str) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    if c.get("docType") != MDL_DOCTYPE:
        out.append(_v("mdoc.doctype", "docType", f"got {c.get('docType')}", ref))
    auth = c.get("issuerSigned", {}).get("issuerAuth", {})
    els = c.get("issuerSigned", {}).get("nameSpaces", {}).get(MDL_NS, {})
    if auth.get("digestAlgorithm") not in ALLOWED_DIGESTS:
        out.append(_v("mdoc.digest", "issuerAuth.digestAlgorithm", f"got {auth.get('digestAlgorithm')}", ref))
    missing = [e for e in MDL_MANDATORY if e not in els]
    if missing:
        out.append(_v("mdoc.elements", "nameSpaces", f"missing {', '.join(missing)}", ref))
    nonbool = sorted(k for k, v in els.items() if k.startswith("age_over_") and not isinstance(v, bool))
    if nonbool:
        out.append(_v("mdoc.age_over", "nameSpaces", f"not boolean: {', '.join(nonbool)}", ref))
    vi = auth.get("validityInfo", {})
    vf, vu = _d(vi.get("validFrom")), _d(vi.get("validUntil"))
    if vf is None or vu is None or vf >= vu:
        out.append(_v("vc.validity", "validityInfo", f"{vi.get('validFrom')} to {vi.get('validUntil')}", ref))
    elif (vu - vf).days > MAX_MSO_DAYS:
        out.append(_v("mdoc.mso_validity", "validityInfo", f"{(vu - vf).days} days", ref))
    sensitive = sorted(set(els) & SENSITIVE)
    if sensitive:
        out.append(_v("vc.pii", "nameSpaces", f"elements {', '.join(sensitive)}", ref))
    out += check_status(auth.get("status"), "issuerAuth.status", ref)
    if auth.get("alg") not in ALLOWED_ALGS:
        out.append(_v("sig.alg", "issuerAuth.alg", f"got {auth.get('alg')}", ref))
    na = _d(auth.get("dsc_not_after"))
    if vu and (na is None or na < vu):
        out.append(_v("key.cover", "issuerAuth.dsc_not_after",
                      f"certificate ends {auth.get('dsc_not_after')}, credential ends {vu}", ref))
    return out


def check_credential(c: dict[str, Any], ref: str = "") -> list[dict[str, str]]:
    return check_mdoc(c, ref) if "docType" in c else check_vc(c, ref)


def validate_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    meta, offer = bundle["issuer_metadata"], bundle["offer"]
    viol = check_metadata(meta) + check_offer(offer, meta)
    for err in bundle.get("build_errors", []):
        viol.append(_v("map.parse", err["field"], err["detail"], err["record"]))
    for cred in bundle["credentials"]:
        viol += check_credential(cred["credential"], cred["record"])
    skipped = len(bundle.get("build_errors", []))
    return {"violations": viol, "ready": not viol, "rules_checked": len(RULES),
            "credentials_checked": len(bundle["credentials"]), "records_skipped": skipped,
            "deferred": skipped > 0 and not bundle["credentials"]}


def rules_list() -> list[dict[str, str]]:
    return [asdict(r) for r in RULES.values()]
