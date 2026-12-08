"""FHIR R4 collection bundle: one vital-signs-panel Observation per reading, plus Provenance."""
from __future__ import annotations

PANEL = ("85353-1", "Vital signs, weight, height, head circumference, oxygen saturation and BMI panel")
COMPONENTS = {
    "hr": ("8867-4", "Heart rate", "/min", "/min"),
    "sbp": ("8480-6", "Systolic blood pressure", "mm[Hg]", "mm[Hg]"),
    "spo2": ("59408-5", "Oxygen saturation in Arterial blood by Pulse oximetry", "%", "%"),
    "rr": ("9279-1", "Respiratory rate", "/min", "/min"),
    "temp": ("8310-5", "Body temperature", "Cel", "Cel"),
}
EPOCH = "2026-01-01T00:00:00Z"


def _stamp(ts: int) -> str:
    h, rem = divmod(ts, 3600)
    m, s = divmod(rem, 60)
    return f"2026-01-01T{h:02d}:{m:02d}:{s:02d}Z"


def bundle(subject: str, device: str, records: list[dict], limit: int = 12) -> dict:
    recs = records[-limit:]
    entries = []
    for r in recs:
        comps = [{"code": {"coding": [{"system": "http://loinc.org", "code": c, "display": d}]},
                  "valueQuantity": {"value": r["v"][k], "unit": u, "system": "http://unitsofmeasure.org", "code": ucum}}
                 for k, (c, d, u, ucum) in COMPONENTS.items() if k in r["v"]]
        entries.append({"fullUrl": f"urn:uuid:obs-{device}-{r['seq']}", "resource": {
            "resourceType": "Observation", "id": f"obs-{device}-{r['seq']}", "status": "final",
            "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/observation-category", "code": "vital-signs"}]}],
            "code": {"coding": [{"system": "http://loinc.org", "code": PANEL[0], "display": PANEL[1]}]},
            "subject": {"reference": f"Patient/{subject}"},
            "device": {"reference": f"Device/{device}"},
            "effectiveDateTime": _stamp(r["ts"]),
            "component": comps}})
    entries.append({"fullUrl": f"urn:uuid:prov-{device}", "resource": {
        "resourceType": "Provenance", "id": f"prov-{device}",
        "target": [{"reference": f"Observation/obs-{device}-{r['seq']}"} for r in recs],
        "recorded": _stamp(recs[-1]["ts"]) if recs else EPOCH,
        "agent": [{"who": {"reference": f"Device/{device}"}}],
        "signature": [{"type": [{"system": "urn:iso-astm:E1762-95:2013", "code": "1.2.840.10065.1.12.1.5"}],
                       "when": _stamp(recs[-1]["ts"]) if recs else EPOCH, "who": {"reference": f"Device/{device}"},
                       "data": recs[-1]["sig"] if recs else ""}]}})
    return {"resourceType": "Bundle", "type": "collection", "entry": entries}


def validate(b: dict) -> list[str]:
    errs = []
    if b.get("resourceType") != "Bundle" or b.get("type") != "collection":
        errs.append("not a collection Bundle")
    ids = set()
    for e in b.get("entry", []):
        res = e.get("resource", {})
        ids.add(f"{res.get('resourceType')}/{res.get('id')}")
        if res.get("resourceType") == "Observation":
            if res.get("status") != "final":
                errs.append(f"{res['id']}: status")
            if not res.get("effectiveDateTime"):
                errs.append(f"{res['id']}: effectiveDateTime")
            for c in res.get("component", []):
                q = c.get("valueQuantity", {})
                if not (c.get("code", {}).get("coding") and "value" in q and q.get("system") and q.get("code")):
                    errs.append(f"{res['id']}: component incomplete")
    for e in b.get("entry", []):
        res = e["resource"]
        if res["resourceType"] == "Provenance":
            errs += [f"provenance target missing: {t['reference']}" for t in res["target"] if t["reference"] not in ids]
    return errs
