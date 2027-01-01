"""FHIR R4 DiagnosticReport and Provenance, with our own required-field check (not a FHIR validator).

Status codes: https://www.hl7.org/fhir/R4/valueset-diagnostic-report-status.html
"""

import base64
import binascii
import hashlib
import re

STATUSES = ["registered", "partial", "preliminary", "final", "amended", "corrected", "appended", "cancelled", "entered-in-error", "unknown"]
ROLES = ["derivation", "revision", "quotation", "source", "removal"]


def missing_fields(resource):
    """Required elements that are absent or wrong."""
    missing = []
    if resource.get("resourceType") == "DiagnosticReport":
        if resource.get("status") not in STATUSES:
            missing.append("status")
        if not resource.get("code"):
            missing.append("code")
    elif resource.get("resourceType") == "Provenance":
        missing += [name for name in ("target", "recorded", "agent") if not resource.get(name)]
        if any(not a.get("who") for a in resource.get("agent") or []):
            missing.append("agent.who")
        entities = resource.get("entity") or []
        if any(e.get("role") not in ROLES for e in entities):
            missing.append("entity.role")
        if any(not e.get("what") for e in entities):
            missing.append("entity.what")
    else:
        missing.append("resourceType")
    return missing


def digest(findings, summary):
    return "sha256:" + hashlib.sha256(("\n".join(findings) + "\n--\n" + "\n".join(summary)).encode()).hexdigest()


def diagnostic_report(number, title, findings, summary, status, issued=None):
    text = "Findings:\n" + "\n".join(findings) + "\nImpression:\n" + "\n".join(summary)
    resource = {"resourceType": "DiagnosticReport", "id": f"made-up-report-{number}", "status": status,
                "code": {"text": title}, "conclusion": " ".join(summary),
                "presentedForm": [{"contentType": "text/plain", "data": base64.b64encode(text.encode()).decode()}]}
    if issued:
        resource["issued"] = issued
    return resource


def provenance(number, who, recorded, signed, received):
    revised = signed != received
    return {"resourceType": "Provenance",
            "target": [{"reference": f"DiagnosticReport/made-up-report-{number}",
                        "identifier": {"value": signed}}],
            "recorded": recorded,
            "agent": [{"who": {"display": who}}],
            "entity": [{"role": "revision" if revised else "source",
                        "what": {"display": "The wording as first received", "identifier": {"value": received}}}]}


def sentences_of(resource):
    """(findings, summary) from the plain text of presentedForm, or None."""
    try:
        text = base64.b64decode(resource["presentedForm"][0]["data"], validate=True).decode()
    except (KeyError, IndexError, TypeError, binascii.Error, UnicodeDecodeError):
        return None
    parts = re.split(r"^\s*(?:findings|impression|summary)\s*:", text, flags=re.IGNORECASE | re.MULTILINE)
    if len(parts) != 3:
        return None
    return tuple([s.strip() for s in re.split(r"\n|(?<=[.!?])\s+", part) if s.strip()] for part in parts[1:])
