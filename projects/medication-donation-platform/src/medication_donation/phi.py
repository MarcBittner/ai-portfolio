"""PHI masking for partner messages: direct identifiers become keyed digests and free text is scrubbed.

The raw payload is used in memory only. Callers persist the masked payload and the list of masked paths.
"""

import hashlib
import json
import re

PHI_KEYS = {
    "patientname": "identifier",
    "contactname": "identifier",
    "name": "identifier",
    "given": "identifier",
    "family": "identifier",
    "dob": "date_of_birth",
    "birthdate": "date_of_birth",
    "dateofbirth": "date_of_birth",
    "mrn": "medical_record",
    "memberid": "medical_record",
    "identifier": "medical_record",
    "address": "address",
    "street": "address",
    "city": "address",
    "postalcode": "address",
    "zip": "address",
    "phone": "contact",
    "telecom": "contact",
    "email": "contact",
}

PATTERNS = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("phone", re.compile(r"\b(?:\d{3}[-.]\d{3}[-.]\d{4}|\d{3}[-.]\d{4})\b")),
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
]


def _token(category: str, path: str, value) -> str:
    raw = json.dumps({"path": path, "value": value}, sort_keys=True, default=str)
    return f"[PHI:{category}:{hashlib.sha256(raw.encode()).hexdigest()[:10]}]"


def _mask_value(value, path: str, masked_fields: list[dict]):
    if isinstance(value, dict):
        out = {}
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else key
            category = PHI_KEYS.get(str(key).lower())
            if category:
                out[key] = _token(category, child_path, child)
                masked_fields.append({"path": child_path, "category": category})
            else:
                out[key] = _mask_value(child, child_path, masked_fields)
        return out
    if isinstance(value, list):
        return [_mask_value(item, f"{path}[{i}]", masked_fields) for i, item in enumerate(value)]
    if isinstance(value, str):
        text = value
        for name, pattern in PATTERNS:
            if pattern.search(text):
                digest = _token(name, path, text)
                masked_fields.append({"path": path, "category": name})
                text = pattern.sub(digest, text)
        return text
    return value


def mask(payload: dict) -> tuple[dict, list[dict]]:
    masked_fields: list[dict] = []
    masked = _mask_value(payload, "", masked_fields)
    return masked, masked_fields


def _leaves(value, out: list[str]) -> list[str]:
    if isinstance(value, dict):
        for child in value.values():
            _leaves(child, out)
    elif isinstance(value, list):
        for child in value:
            _leaves(child, out)
    elif value is not None:
        out.append(str(value))
    return out


def raw_phi_removed(original: dict, masked: dict) -> bool:
    """True when none of the raw identifier values from the original payload survive in the masked copy.

    Only values at recognized PHI keys are compared, so ordinary strings like a reference id are ignored.
    """
    sensitive: list[str] = []

    def collect(value, key_hit: bool):
        if isinstance(value, dict):
            for key, child in value.items():
                hit = key_hit or str(key).lower() in PHI_KEYS
                collect(child, hit)
        elif isinstance(value, list):
            for child in value:
                collect(child, key_hit)
        elif key_hit and value is not None:
            sensitive.extend(_leaves(value, []))

    collect(original, False)
    masked_text = json.dumps(masked, default=str)
    return all(value not in masked_text for value in sensitive if len(str(value)) >= 2)
