"""Turns a customer's legacy records and issuer settings into the issuance artefacts: issuer
metadata, an OpenID4VCI offer and one credential per record. Mapping errors are reported, never
swallowed, so a skipped record cannot pass as a ready flow."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from . import standards as std

URN_PRE = "urn:ietf:params:oauth:grant-type:pre-authorized_code"
DATE_FORMATS = ["%m/%d/%Y", "%d/%m/%Y", "%Y-%m-%d"]


def parse_date(s: str, fmt: str) -> date:
    return datetime.strptime(s, fmt).date()  # noqa: DTZ007


def infer_date_format(records: list[dict[str, Any]]) -> str | None:
    """The one candidate format under which every date-like field parses; None if several fit."""
    vals = [v for r in records for k, v in r.items() if k.endswith("_date") and isinstance(v, str)]
    fits = []
    for fmt in DATE_FORMATS:
        try:
            for v in vals:
                parse_date(v, fmt)
            fits.append(fmt)
        except ValueError:
            continue
    return fits[0] if len(fits) == 1 else None


def _age_over(birth: date, n: int) -> bool:
    return (std_today() - birth).days >= int(n * 365.2425)


def std_today() -> date:
    from .data import AS_OF
    return AS_OF


def _issuer_metadata(c: dict[str, Any]) -> dict[str, Any]:
    m = c["mapping"]
    cid = c["credential_type"]
    fmt = "mso_mdoc" if c["format"] == "mdoc" else "vc+sd-jwt"
    return {
        "credential_issuer": m["issuer_url"],
        "credential_endpoint": m["issuer_url"].rstrip("/") + "/credential",
        "credential_configurations_supported": {
            cid: {"format": fmt, "cryptographic_binding_methods_supported": ["jwk"],
                  "credential_signing_alg_values_supported": [m["alg"]]},
        },
    }


def _offer(c: dict[str, Any]) -> dict[str, Any]:
    m = c["mapping"]
    pre: dict[str, Any] = {"pre-authorized_code": "<one-time code>"}
    if m["tx_code"]:
        pre["tx_code"] = {"input_mode": "numeric", "length": 6}
    return {"credential_issuer": m["issuer_url"],
            "credential_configuration_ids": [c["credential_type"]], "grants": {URN_PRE: pre}}


def _status(m: dict[str, Any], idx: int) -> dict[str, Any] | None:
    if not m["status_list_url"]:
        return None
    return {"type": "BitstringStatusListEntry", "statusPurpose": "revocation",
            "statusListIndex": str(94000 + idx), "statusListCredential": m["status_list_url"]}


def _vc(c: dict[str, Any], rec: dict[str, Any], issue: date, idx: int) -> dict[str, Any]:
    m = c["mapping"]
    subject = {"name": f"{rec['given_name']} {rec['family_name']}"}
    for k in ("licence_number", "profession", "case_number"):
        if k in rec:
            subject[k] = rec[k]
    if c["credential_type"] == "BenefitsEligibility":
        subject["eligibility"] = "active"
    if m["include_ssn"] and "ssn" in rec:
        subject["ssn"] = rec["ssn"]
    exp = issue + timedelta(days=m["validity_days"])
    out: dict[str, Any] = {
        "@context": [std.VC_CONTEXT], "type": ["VerifiableCredential", c["credential_type"]],
        "issuer": m["issuer_url"], "validFrom": issue.isoformat(), "validUntil": exp.isoformat(),
        "credentialSubject": subject,
        "proof": {"alg": m["alg"], "kid": m["issuer_url"] + "#key-1",
                  "certNotAfter": m["dsc_not_after"]},
    }
    st = _status(m, idx)
    if st:
        out["credentialStatus"] = st
    return out


def _mdoc(c: dict[str, Any], rec: dict[str, Any], issue: date, idx: int) -> dict[str, Any]:
    m = c["mapping"]
    birth = parse_date(rec["birth_date"], m["date_format"])
    expiry = parse_date(rec["expiry_date"], m["date_format"])
    els = {
        "family_name": rec["family_name"], "given_name": rec["given_name"],
        "birth_date": birth.isoformat(), "issue_date": issue.isoformat(),
        "expiry_date": expiry.isoformat(), "issuing_country": "US",
        "issuing_authority": "State motor-vehicles agency", "document_number": rec["document_number"],
        "portrait": "<jpeg bytes>", "driving_privileges": [{"vehicle_category_code": "B"}],
        "un_distinguishing_sign": "USA", "age_over_18": _age_over(birth, 18),
        "age_over_21": _age_over(birth, 21),
    }
    status = _status(m, idx)
    auth: dict[str, Any] = {
        "digestAlgorithm": m["digest_alg"], "alg": m["alg"], "dsc_not_after": m["dsc_not_after"],
        "validityInfo": {"signed": issue.isoformat(), "validFrom": issue.isoformat(),
                         "validUntil": (issue + timedelta(days=m["validity_days"])).isoformat()},
        "deviceKeyInfo": {"kty": "EC", "crv": "P-256"},
    }
    if status:
        auth["status"] = status
    return {"docType": m["doctype"], "issuerSigned": {"nameSpaces": {std.MDL_NS: els},
                                                      "issuerAuth": auth}}


def generate(c: dict[str, Any]) -> dict[str, Any]:
    m = c["mapping"]
    creds, errors = [], []
    for i, rec in enumerate(c["records"]):
        try:
            issue = parse_date(rec["issue_date"], m["date_format"])
            if c["format"] == "vc":
                parse_date(rec["expiry_date"], m["date_format"])
            doc = (_mdoc if c["format"] == "mdoc" else _vc)(c, rec, issue, i)
        except ValueError as e:
            bad = next((f for f in ("birth_date", "issue_date", "expiry_date")
                        if f in rec and not _fits(rec[f], m["date_format"])), "issue_date")
            errors.append({"record": rec["id"], "field": bad,
                           "detail": f"{rec.get(bad)!r} does not match {m['date_format']}: {e}"})
            continue
        if c["format"] == "vc":
            doc = _vc_with_source_expiry(doc, c, rec)
        creds.append({"record": rec["id"], "credential": doc})
    return {"issuer_metadata": _issuer_metadata(c), "offer": _offer(c), "credentials": creds,
            "build_errors": errors, "records": len(c["records"])}


def _fits(s: str, fmt: str) -> bool:
    try:
        parse_date(s, fmt)
    except ValueError:
        return False
    return True


def _vc_with_source_expiry(doc: dict[str, Any], c: dict[str, Any], rec: dict[str, Any]) -> dict[str, Any]:
    """The licence expiry from the source system bounds the credential lifetime."""
    m = c["mapping"]
    src = parse_date(rec["expiry_date"], m["date_format"])
    if src.isoformat() < doc["validUntil"]:
        doc["validUntil"] = src.isoformat()
    return doc
