"""FHIR Prior Authorization Support (PAS) payload construction, validation and response parsing.

The shape follows the DaVinci PAS R4 pattern: a request is a Claim with use=preauthorization
inside a collection Bundle, and the payer answers with a ClaimResponse. The validator checks the
subset of elements this demo relies on; it is not a full Implementation Guide conformance test.
All data is synthetic.
"""
from __future__ import annotations

import re
import uuid

PAS_CLAIM_PROFILE = "http://hl7.org/fhir/us/davinci-pas/StructureDefinition/profile-claim"
PAS_RESPONSE_PROFILE = "http://hl7.org/fhir/us/davinci-pas/StructureDefinition/profile-claimresponse"
CPT_SYSTEM = "http://www.ama-assn.org/go/cpt"
ICD10_SYSTEM = "http://hl7.org/fhir/sid/icd-10-cm"
REVIEW_ACTION_SYSTEM = "urn:demo:pas:review-action"
REVIEW_REASON_SYSTEM = "urn:demo:pas:reason"
ADJUDICATION_SYSTEM = "http://terminology.hl7.org/CodeSystem/adjudication"
CLAIM_TYPE_SYSTEM = "http://terminology.hl7.org/CodeSystem/claim-type"
PRIORITY_SYSTEM = "http://terminology.hl7.org/CodeSystem/processpriority"

# X12 278 review action codes carried in the ClaimResponse adjudication reason.
ACTION_CODES = {
    "A1": ("approved", "Certified in total"),
    "A2": ("partial", "Certified in part"),
    "A3": ("denied", "Not certified"),
    "A4": ("pended", "Pended"),
}

STATUS_TITLES = {
    "approved": "Approved",
    "partial": "Partially approved",
    "denied": "Denied",
    "pended": "Pended - more information needed",
}

X12_278_CROSSWALK = [
    {"x12": "BHT03 / TRN02 (reference id)", "pas": "Bundle.identifier.value · Claim.identifier[0].value"},
    {"x12": "UM02 (certification type)", "pas": "Claim.use = preauthorization"},
    {"x12": "UM01 / UM03 (service category and type)", "pas": "Claim.item[0].category · Claim.item[0].productOrService"},
    {"x12": "HI (diagnosis codes)", "pas": "Claim.diagnosis[].diagnosisCodeableConcept"},
    {"x12": "NM1*IL (subscriber / member)", "pas": "Patient resource · Claim.patient"},
    {"x12": "NM1*PR (payer)", "pas": "Organization (insurer) · Claim.insurer"},
    {"x12": "NM1*82 + XX (rendering provider NPI)", "pas": "Practitioner · Organization (provider) · Claim.provider"},
    {"x12": "DTP*036 (service date)", "pas": "Claim.item[0].servicedDate"},
    {"x12": "HCR01 (review action code)", "pas": "ClaimResponse.item[0].adjudication[].reason (A1-A4)"},
    {"x12": "HCR02 / REF (authorization number)", "pas": "ClaimResponse.preAuthRef"},
    {"x12": "HCR03 (reason code)", "pas": "ClaimResponse.item[0].adjudication[].reason.coding"},
]

SAMPLE_NPI = "1234567893"


def _urn(request_id: str, kind: str) -> str:
    return "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, f"pas-demo:{request_id}:{kind}"))


def _name_parts(full: str) -> tuple[str, list[str]]:
    parts = full.strip().split()
    if len(parts) == 1:
        return parts[0], []
    return parts[-1], parts[:-1]


def npi_valid(npi: str) -> bool:
    """10-digit NPI with the standard Luhn check over a leading 80840 prefix."""
    if not re.fullmatch(r"\d{10}", npi or ""):
        return False
    if npi[0] not in "12":
        return False
    total = 0
    for i, ch in enumerate(reversed("80840" + npi)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def sample_request(scenario: str = "approve") -> dict:
    """A synthetic enterprise service bus message carrying a prior-authorization request."""
    req = {
        "event_id": "evt-7f3a91",
        "event_type": "pas.request.received",
        "source": "triage-engine",
        "correlation_id": "corr-2026-0418",
        "submitted_at": "2026-12-20T18:04:00Z",
        "request": {
            "request_id": "PA-2026-000418",
            "patient": {"name": "Jordan Reyes", "birth_date": "1984-03-12", "gender": "female",
                        "member_id": "NW-88213-04"},
            "payer": {"id": "NORTHWIND", "name": "Northwind Health Plan"},
            "provider": {"name": "Cedar Ridge Orthopedics", "npi": SAMPLE_NPI, "physician": "Dr. Priya Nair"},
            "service": {"code": "29881", "code_system": "CPT", "display": "Knee arthroscopy with meniscectomy",
                        "quantity": 1, "service_date": "2026-12-28"},
            "diagnosis": [{"code": "M23.221",
                           "display": "Derangement of posterior horn of medial meniscus due to old tear and injury, right knee"}],
            "urgency": "urgent",
            "clinical_note": "Right knee locking and pain after a twisting injury. Conservative therapy failed. "
                             "MRI shows a medial meniscus tear. Requesting arthroscopy.",
        },
    }
    if scenario == "invalid":
        r = req["request"]
        r["patient"].pop("member_id", None)
        r["provider"]["npi"] = "12345"
        r["service"]["quantity"] = 0
        r["diagnosis"] = []
        r["clinical_note"] = ""
        req["event_id"] = "evt-7f3a92"
        req["request"]["request_id"] = "PA-2026-000419"
    return req


def request_errors(req: dict) -> list[dict]:
    """Field-level checks before a payload is built. Returns an empty list when the request is valid."""
    errs: list[dict] = []

    def err(code: str, field: str, detail: str) -> None:
        errs.append({"code": code, "field": field, "detail": detail})

    patient = req.get("patient") or {}
    if not str(patient.get("name") or "").strip():
        err("MISSING_PATIENT_NAME", "patient.name", "patient name is required")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(patient.get("birth_date") or "")):
        err("MISSING_BIRTH_DATE", "patient.birth_date", "birth date must be YYYY-MM-DD")
    if not str(patient.get("member_id") or "").strip():
        err("MISSING_MEMBER_ID", "patient.member_id", "member id is required for subscriber matching")
    payer = req.get("payer") or {}
    if not str(payer.get("name") or "").strip():
        err("MISSING_PAYER", "payer.name", "payer name is required")
    provider = req.get("provider") or {}
    if not str(provider.get("name") or "").strip():
        err("MISSING_PROVIDER", "provider.name", "provider organization is required")
    if not npi_valid(str(provider.get("npi") or "")):
        err("INVALID_NPI", "provider.npi", "NPI must be 10 digits with a valid check digit")
    service = req.get("service") or {}
    if not str(service.get("code") or "").strip():
        err("MISSING_SERVICE_CODE", "service.code", "CPT/HCPCS service code is required")
    if not str(service.get("display") or "").strip():
        err("MISSING_SERVICE_DISPLAY", "service.display", "service description is required")
    qty = service.get("quantity")
    if not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
        err("INVALID_QUANTITY", "service.quantity", "quantity must be a positive whole number")
    diagnosis = req.get("diagnosis") or []
    if not isinstance(diagnosis, list) or not diagnosis or not all(str(d.get("code") or "").strip() for d in diagnosis):
        err("MISSING_DIAGNOSIS", "diagnosis", "at least one diagnosis code is required")
    if req.get("urgency") not in ("routine", "urgent"):
        err("INVALID_URGENCY", "urgency", "urgency must be routine or urgent")
    if not str(req.get("clinical_note") or "").strip():
        err("MISSING_CLINICAL_NOTE", "clinical_note", "a clinical note is required as supporting information")
    if not str(req.get("request_id") or "").strip():
        err("MISSING_REQUEST_ID", "request_id", "request id is required")
    return errs


def _code_system(code_system: str) -> str:
    cs = (code_system or "CPT").upper()
    if cs == "CPT":
        return CPT_SYSTEM
    if cs == "HCPCS":
        return "https://www.cms.gov/Medicare/Coding/HCPCSReleaseCodeSets"
    return f"urn:demo:code-system:{cs.lower()}"


def build_pas_bundle(req: dict) -> dict:
    """Build a collection Bundle holding the PAS Claim and the resources it references."""
    request_id = str(req["request_id"])
    claim_id = re.sub(r"[^A-Za-z0-9-]", "-", request_id)
    patient = req["patient"]
    payer = req["payer"]
    provider = req["provider"]
    service = req["service"]
    created = str(req.get("submitted_at") or "2026-12-20T18:04:00Z")
    service_date = str(service.get("service_date") or created[:10])
    pp_family, pp_given = _name_parts(patient["name"])
    ph_family, ph_given = _name_parts(provider.get("physician") or provider["name"])

    patient_urn = _urn(request_id, "patient")
    payer_urn = _urn(request_id, "payer")
    provider_urn = _urn(request_id, "provider")
    practitioner_urn = _urn(request_id, "practitioner")
    coverage_urn = _urn(request_id, "coverage")
    claim_urn = _urn(request_id, "claim")

    patient_res = {
        "resourceType": "Patient",
        "id": f"patient-{claim_id}",
        "identifier": [{"system": "urn:demo:member", "value": patient["member_id"]}],
        "name": [{"family": pp_family, "given": pp_given}],
        "gender": patient.get("gender") or "unknown",
        "birthDate": patient["birth_date"],
    }
    payer_res = {
        "resourceType": "Organization",
        "id": f"payer-{claim_id}",
        "identifier": [{"system": "urn:demo:payer", "value": str(payer.get("id") or "PAYER")}],
        "name": payer["name"],
    }
    provider_res = {
        "resourceType": "Organization",
        "id": f"provider-{claim_id}",
        "identifier": [{"system": "http://hl7.org/fhir/sid/us-npi", "value": provider["npi"]}],
        "name": provider["name"],
    }
    practitioner_res = {
        "resourceType": "Practitioner",
        "id": f"practitioner-{claim_id}",
        "identifier": [{"system": "http://hl7.org/fhir/sid/us-npi", "value": provider["npi"]}],
        "name": [{"family": ph_family, "given": ph_given}],
    }
    coverage_res = {
        "resourceType": "Coverage",
        "id": f"coverage-{claim_id}",
        "status": "active",
        "type": {"coding": [{"system": "urn:demo:coverage-type", "code": "health", "display": "Health plan"}]},
        "subscriberId": patient["member_id"],
        "beneficiary": {"reference": patient_urn},
        "relationship": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/subscriber-relationship", "code": "self"}]},
        "payor": [{"reference": payer_urn}],
    }
    diagnosis = []
    for i, d in enumerate(req.get("diagnosis") or [], start=1):
        diagnosis.append({
            "sequence": i,
            "diagnosisCodeableConcept": {"coding": [{"system": ICD10_SYSTEM, "code": d["code"], "display": d.get("display", "")}]},
        })
    diagnosis_sequences = [d["sequence"] for d in diagnosis]
    claim = {
        "resourceType": "Claim",
        "id": f"claim-{claim_id}",
        "meta": {"profile": [PAS_CLAIM_PROFILE]},
        "identifier": [{"system": "urn:demo:pas:request", "value": request_id}],
        "status": "active",
        "type": {"coding": [{"system": CLAIM_TYPE_SYSTEM, "code": req.get("claim_type") or "professional"}]},
        "use": "preauthorization",
        "patient": {"reference": patient_urn, "display": patient["name"]},
        "created": created,
        "insurer": {"reference": payer_urn, "display": payer["name"]},
        "provider": {"reference": provider_urn, "display": provider["name"]},
        "priority": {"coding": [{"system": PRIORITY_SYSTEM, "code": req["urgency"], "display": req["urgency"].title()}]},
        "insurance": [{"sequence": 1, "focal": True, "coverage": {"reference": coverage_urn}}],
        "diagnosis": diagnosis,
        "item": [{
            "sequence": 1,
            "category": {"coding": [{"system": "http://snomed.info/sct", "code": "387713003", "display": "Surgical procedure"}]},
            "productOrService": {"coding": [{"system": _code_system(service.get("code_system", "CPT")),
                                             "code": service["code"], "display": service.get("display", "")}]},
            "servicedDate": service_date,
            "quantity": {"value": service["quantity"]},
            "diagnosisSequence": diagnosis_sequences,
        }],
        "supportingInfo": [{
            "sequence": 1,
            "category": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/claiminformationcategory",
                                     "code": "info", "display": "Information"}]},
            "valueString": req["clinical_note"],
        }],
    }
    entries = [
        (claim_urn, claim),
        (patient_urn, patient_res),
        (coverage_urn, coverage_res),
        (payer_urn, payer_res),
        (provider_urn, provider_res),
        (practitioner_urn, practitioner_res),
    ]
    return {
        "resourceType": "Bundle",
        "id": f"pas-bundle-{claim_id}",
        "type": "collection",
        "timestamp": created,
        "identifier": {"system": "urn:demo:pas:request", "value": request_id},
        "entry": [{"fullUrl": urn, "resource": res} for urn, res in entries],
    }


def _find_resource(bundle: dict, ref: str | None) -> dict | None:
    if not ref:
        return None
    for entry in bundle.get("entry") or []:
        if entry.get("fullUrl") == ref:
            return entry.get("resource")
    return None


def _resources(bundle: dict, resource_type: str) -> list[dict]:
    return [e.get("resource") or {} for e in bundle.get("entry") or [] if (e.get("resource") or {}).get("resourceType") == resource_type]


def validate_pas_bundle(bundle: dict) -> list[dict]:
    """Check the PAS elements this demo relies on. Returns one {name, pass, detail} per rule."""
    checks: list[dict] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "pass": bool(ok), "detail": detail})

    claims = _resources(bundle, "Claim")
    add("Bundle.type is collection", bundle.get("resourceType") == "Bundle" and bundle.get("type") == "collection",
        f"got type={bundle.get('type')!r}")
    add("Bundle contains a Claim resource", len(claims) == 1, f"found {len(claims)}")
    claim = claims[0] if claims else {}
    add("Claim.use is preauthorization", claim.get("use") == "preauthorization", f"got {claim.get('use')!r}")
    profiles = (claim.get("meta") or {}).get("profile") or []
    add("Claim carries the PAS profile URL", PAS_CLAIM_PROFILE in profiles, "profile-claim" if profiles else "no meta.profile")
    patient_res = _find_resource(bundle, (claim.get("patient") or {}).get("reference"))
    add("Claim.patient resolves to a Patient in the bundle",
        isinstance(patient_res, dict) and patient_res.get("resourceType") == "Patient",
        str((claim.get("patient") or {}).get("reference")))
    insurer_res = _find_resource(bundle, (claim.get("insurer") or {}).get("reference"))
    add("Claim.insurer resolves to an Organization in the bundle",
        isinstance(insurer_res, dict) and insurer_res.get("resourceType") == "Organization",
        str((claim.get("insurer") or {}).get("reference")))
    provider_res = _find_resource(bundle, (claim.get("provider") or {}).get("reference"))
    add("Claim.provider resolves to a provider resource",
        isinstance(provider_res, dict) and provider_res.get("resourceType") in ("Organization", "Practitioner"),
        str((claim.get("provider") or {}).get("reference")))
    insurance = claim.get("insurance") or []
    cov_ref = (insurance[0].get("coverage") or {}).get("reference") if insurance else None
    cov_res = _find_resource(bundle, cov_ref)
    add("Focal insurance coverage resolves to a Coverage",
        bool(insurance) and insurance[0].get("focal") is True and isinstance(cov_res, dict) and cov_res.get("resourceType") == "Coverage",
        str(cov_ref))
    priority = ((claim.get("priority") or {}).get("coding") or [{}])[0].get("code")
    add("Claim.priority is routine or urgent", priority in ("routine", "urgent"), f"got {priority!r}")
    ident = (claim.get("identifier") or [{}])[0].get("value")
    add("Claim.identifier has the request id", bool(ident), str(ident))
    add("Claim.created timestamp present", bool(claim.get("created")), str(claim.get("created")))
    diag_ok = any(
        any(c.get("system") == ICD10_SYSTEM and c.get("code") for c in ((d.get("diagnosisCodeableConcept") or {}).get("coding") or []))
        for d in claim.get("diagnosis") or []
    )
    add("Claim.diagnosis has an ICD-10 code", diag_ok, f"{len(claim.get('diagnosis') or [])} diagnosis entries")
    items = claim.get("item") or []
    item_ok = bool(items) and all(
        ((i.get("productOrService") or {}).get("coding") or [{}])[0].get("code")
        and isinstance((i.get("quantity") or {}).get("value"), (int, float))
        and (i.get("quantity") or {}).get("value", 0) > 0
        and i.get("servicedDate")
        for i in items
    )
    add("Claim.item has a coded service, positive quantity and service date", item_ok, f"{len(items)} item(s)")
    info_ok = any(str(s.get("valueString") or "").strip() for s in claim.get("supportingInfo") or [])
    add("Claim.supportingInfo carries clinical information", info_ok, f"{len(claim.get('supportingInfo') or [])} entry(s)")
    return checks


def sample_response(scenario: str = "approved") -> dict:
    """A synthetic payer ClaimResponse bundle built on top of the sample request."""
    req = sample_request("approve")
    if scenario == "partial":
        req["request"]["service"]["quantity"] = 2
        req["request"]["request_id"] = "PA-2026-000420"
    bundle = build_pas_bundle(req["request"])
    request_id = req["request"]["request_id"]
    claim_urn = _urn(request_id, "claim")
    patient_urn = _urn(request_id, "patient")
    payer_urn = _urn(request_id, "payer")
    practitioner_urn = _urn(request_id, "practitioner")
    profiles = {
        "approved": ("A1", "complete", "Certified in total per plan clinical criteria.", "AUTH-NW-77412", 1,
                     None, None, "2026-12-20T19:22:00Z"),
        "partial": ("A2", "complete", "Certified in part: one of two requested units approved.", "AUTH-NW-77413", 1,
                    "LOWER_QUANTITY", "Plan criteria support one unit; the second unit needs step therapy.", "2026-12-20T19:24:00Z"),
        "denied": ("A3", "complete", "Not certified: plan criteria require documented conservative therapy first.", None, 0,
                   "NOT_MEDICALLY_NECESSARY", "Does not meet plan clinical criteria: no documented course of conservative therapy.", "2026-12-20T19:26:00Z"),
        "pended": ("A4", "queued", "Pended: additional clinical documentation required.", None, 0,
                   "NEED_CLINICAL_NOTES", "Provide the operative report and prior conservative therapy notes.", "2026-12-20T19:28:00Z"),
    }
    if scenario not in profiles:
        scenario = "approved"
    action, outcome, disposition, pre_auth_ref, qty, reason_code, reason_display, created = profiles[scenario]
    _, action_label = ACTION_CODES[action]
    reason_codings = [{"system": REVIEW_ACTION_SYSTEM, "code": action, "display": action_label}]
    if reason_code:
        reason_codings.append({"system": REVIEW_REASON_SYSTEM, "code": reason_code, "display": reason_display})
    cr = {
        "resourceType": "ClaimResponse",
        "id": f"claimresponse-{request_id}",
        "meta": {"profile": [PAS_RESPONSE_PROFILE]},
        "identifier": [{"system": "urn:demo:pas:request", "value": request_id}],
        "status": "active",
        "type": {"coding": [{"system": CLAIM_TYPE_SYSTEM, "code": "professional"}]},
        "use": "preauthorization",
        "patient": {"reference": patient_urn},
        "created": created,
        "insurer": {"reference": payer_urn},
        "requestor": {"reference": practitioner_urn},
        "request": {"reference": claim_urn},
        "outcome": outcome,
        "disposition": disposition,
        "item": [{
            "itemSequence": 1,
            "adjudication": [{
                "category": {"coding": [{"system": ADJUDICATION_SYSTEM, "code": "benefit", "display": "Benefit"}]},
                "reason": {"coding": reason_codings},
                "value": qty,
            }],
        }],
    }
    if pre_auth_ref:
        cr["preAuthRef"] = pre_auth_ref
    bundle["entry"].append({"fullUrl": _urn(request_id, "claimresponse"), "resource": cr})
    bundle["type"] = "collection"
    return bundle


def parse_claim_response(bundle: dict) -> dict:
    """Read a payer ClaimResponse bundle into the normalized decision the engines consume."""
    errors: list[dict] = []
    responses = _resources(bundle, "ClaimResponse")
    if not responses:
        return {"ok": False, "errors": [{"code": "MISSING_CLAIM_RESPONSE", "detail": "no ClaimResponse resource in the bundle"}],
                "decision": None}
    cr = responses[0]
    claims = _resources(bundle, "Claim")
    claim = claims[0] if claims else {}
    adjudication = (((cr.get("item") or [{}])[0]).get("adjudication") or [{}])[0]
    reason_codings = ((adjudication.get("reason") or {}).get("coding") or [])
    action_code = next((c.get("code") for c in reason_codings if c.get("system") == REVIEW_ACTION_SYSTEM), None)
    outcome = cr.get("outcome")
    disposition = str(cr.get("disposition") or "")
    if not action_code:
        if outcome == "queued":
            action_code = "A4"
        elif "denied" in disposition.lower() or "not certified" in disposition.lower():
            action_code = "A3"
        elif outcome == "complete":
            action_code = "A1"
    if action_code not in ACTION_CODES:
        return {"ok": False, "errors": [{"code": "UNKNOWN_REVIEW_ACTION",
                                         "detail": f"ClaimResponse adjudication has no recognized review action (outcome={outcome!r})"}],
                "decision": None}
    status, action_label = ACTION_CODES[action_code]
    if outcome == "queued":
        status = "pended"
    reason_coding = next((c for c in reason_codings if c.get("system") == REVIEW_REASON_SYSTEM), None)
    reason = (reason_coding or {}).get("display") or disposition
    reason_code = (reason_coding or {}).get("code")
    claim_identifier = ((claim.get("identifier") or [{}])[0]).get("value")
    cr_identifier = ((cr.get("identifier") or [{}])[0]).get("value")
    request_id = claim_identifier or cr_identifier or ""
    if not request_id:
        errors.append({"code": "MISSING_REQUEST_ID", "detail": "no request identifier on the ClaimResponse or Claim"})
    item = (claim.get("item") or [{}])[0]
    product = ((item.get("productOrService") or {}).get("coding") or [{}])[0]
    requested_qty = (item.get("quantity") or {}).get("value")
    approved_qty = adjudication.get("value")
    if not isinstance(approved_qty, (int, float)):
        approved_qty = requested_qty if status == "approved" else 0
    patient_res = _find_resource(bundle, (claim.get("patient") or {}).get("reference")) or \
        _find_resource(bundle, (cr.get("patient") or {}).get("reference")) or {}
    patient_name = " ".join((((patient_res.get("name") or [{}])[0]).get("given") or []) +
                            [((patient_res.get("name") or [{}])[0]).get("family") or ""]).strip()
    member_id = ((patient_res.get("identifier") or [{}])[0]).get("value") or ""
    payer_res = _find_resource(bundle, (claim.get("insurer") or {}).get("reference")) or \
        _find_resource(bundle, (cr.get("insurer") or {}).get("reference")) or {}
    provider_res = _find_resource(bundle, (claim.get("provider") or {}).get("reference")) or {}
    priority = ((claim.get("priority") or {}).get("coding") or [{}])[0].get("code") or "routine"
    decision = {
        "request_id": request_id,
        "status": status,
        "status_title": STATUS_TITLES[status],
        "action_code": action_code,
        "action": action_label,
        "outcome": outcome,
        "approved_quantity": int(approved_qty),
        "requested_quantity": int(requested_qty) if isinstance(requested_qty, (int, float)) else int(approved_qty),
        "auth_reference": cr.get("preAuthRef"),
        "reason_code": reason_code,
        "reason": reason,
        "disposition": disposition,
        "service": {"code": product.get("code", ""), "display": product.get("display", "")},
        "patient": {"name": patient_name, "member_id": member_id},
        "payer": payer_res.get("name", ""),
        "provider": provider_res.get("name", ""),
        "urgency": priority,
        "decided_at": cr.get("created") or "",
    }
    return {"ok": not errors, "errors": errors, "decision": decision}
