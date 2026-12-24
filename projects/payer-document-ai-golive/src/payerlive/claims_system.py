"""A stand-in for the customer's claims system, with the strict rules that break real integrations."""

import hashlib
import hmac
import json
import re
import secrets

WEBHOOK_SECRET = secrets.token_hex(16)

TARGET_FIELDS = {"member_id": "subscriberId", "member_name": "patientName", "dob": "patientBirthDate",
                 "cpt": "procedureCode", "icd10": "diagnosisCode", "service_date": "serviceDate",
                 "npi": "orderingProviderNpi"}
DEFAULT_MAPPING = {"member_id_format": "as_read", "date_format": "iso", "icd10_format": "as_read"}
MAPPING_CHOICES = {"member_id_format": ("as_read", "digits_only"), "date_format": ("iso", "us"),
                   "icd10_format": ("as_read", "no_dot")}


def build_payload(values: dict, mapping: dict) -> dict:
    out = {}
    for ours, theirs in TARGET_FIELDS.items():
        value = values[ours]
        if ours == "member_id" and mapping["member_id_format"] == "digits_only":
            value = value.removeprefix("LMH-")
        if ours in ("dob", "service_date") and mapping["date_format"] == "us" and value:
            y, m, d = value.split("-")
            value = f"{m}/{d}/{y}"
        if ours == "icd10" and mapping["icd10_format"] == "no_dot":
            value = value.replace(".", "")
        out[theirs] = value
    return out


def receive(payload: dict, key: str, received: dict) -> tuple[int, dict]:
    if key in received:
        return 409, {"error": "duplicate", "authorizationId": received[key]}
    errors = []
    if not re.fullmatch(r"\d{6}", payload.get("subscriberId", "")):
        errors.append("subscriberId must be 6 digits, without the plan prefix")
    for name in ("patientBirthDate", "serviceDate"):
        if not re.fullmatch(r"\d{2}/\d{2}/\d{4}", payload.get(name, "")):
            errors.append(f"{name} must be MM/DD/YYYY")
    if not re.fullmatch(r"[A-Z]\d{2}[A-Z0-9]{0,4}", payload.get("diagnosisCode", "")):
        errors.append("diagnosisCode must be written without the dot")
    if errors:
        return 422, {"errors": errors}
    received[key] = f"LM-AUTH-{5000 + len(received) + 1}"
    return 201, {"authorizationId": received[key], "status": "pended for clinical review"}


def sign(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def status_webhook(auth_id: str, secret: str) -> tuple[bytes, str]:
    body = json.dumps({"authorizationId": auth_id, "status": "approved"}).encode()
    return body, sign(body, secret)


def verify(body: bytes, signature: str) -> bool:
    return hmac.compare_digest(sign(body, WEBHOOK_SECRET), signature)
