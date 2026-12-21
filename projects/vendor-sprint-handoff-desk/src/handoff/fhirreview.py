from __future__ import annotations

import json
import re
from datetime import date

STATUS = {"registered", "preliminary", "final", "amended", "corrected", "cancelled", "entered-in-error", "unknown"}
SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")

SAMPLE = {
    "resourceType": "Observation",
    "status": "done",
    "code": {"coding": [{"system": "http://loinc.org", "code": "4548-4", "display": "Hemoglobin A1c"}]},
    "effectiveDateTime": "2026-13-02",
    "valueQuantity": {"value": 6.9},
    "note": [{"text": "Patient SSN 123-45-6789 confirmed by phone"}],
}


def review(text: str) -> list[dict]:
    try:
        r = json.loads(text)
    except ValueError as e:
        return [{"level": "error", "path": "", "text": f"not valid JSON: {e.msg}"}]
    if not isinstance(r, dict):
        return [{"level": "error", "path": "", "text": "expected one JSON object"}]
    f: list[dict] = []

    def add(level: str, path: str, msg: str) -> None:
        f.append({"level": level, "path": path, "text": msg})

    if r.get("resourceType") != "Observation":
        add("error", "resourceType", "this review is for Observation resources")
    if r.get("status") not in STATUS:
        add("error", "status", f"status {r.get('status')!r} is not in the R4 value set (required field)")
    codings = (r.get("code") or {}).get("coding") or []
    if not codings:
        add("error", "code", "code with a coding is required")
    for c in codings:
        if not c.get("system") or not c.get("code"):
            add("error", "code.coding", "each coding needs system and code")
        elif c["system"] != "http://loinc.org":
            add("warn", "code.coding.system", "lab results are expected to use LOINC")
    ref = (r.get("subject") or {}).get("reference", "")
    if not re.fullmatch(r"Patient/[A-Za-z0-9\-.]{1,64}", ref):
        add("error", "subject.reference", "needs a Patient/<id> reference, otherwise the result belongs to nobody")
    eff = r.get("effectiveDateTime")
    if eff is None:
        add("warn", "effectiveDateTime", "no clinical time recorded")
    else:
        try:
            date.fromisoformat(str(eff)[:10])
        except ValueError:
            add("error", "effectiveDateTime", f"{eff!r} is not a real date")
    q = r.get("valueQuantity")
    if q is not None:
        if not isinstance(q.get("value"), (int, float)):
            add("error", "valueQuantity.value", "value must be a number")
        for k in ("unit", "system", "code"):
            if not q.get(k):
                add("error", f"valueQuantity.{k}", f"a quantity without {k} cannot be compared across labs")
    elif not any(k.startswith("value") for k in r):
        add("warn", "value[x]", "no result value and no dataAbsentReason" if "dataAbsentReason" not in r else "")
    if SSN.search(json.dumps(r)):
        add("error", "note", "a social security number is in free text: PHI that does not belong in this resource")
    return [x for x in f if x["text"]]
