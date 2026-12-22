"""Invented patients and lab messages."""

import json

PATIENTS = {
    "MRN-1001": ("Ava Reyes", "2018-03-14"),
    "MRN-1002": ("Noah Kim", "2015-09-02"),
    "MRN-1003": ("Mia Okafor", "1991-11-23"),
}

NOTES = [
    ("MRN-1001", "2026-11-03", "Hives around the mouth within minutes of a peanut butter cracker. Epinephrine autoinjector prescribed."),
    ("MRN-1001", "2026-11-03", "Eats baked egg in muffins without symptoms."),
    ("MRN-1002", "2026-10-20", "Sneezing and itchy eyes each spring; wheeze during exercise. A cat lives at home."),
    ("MRN-1003", "2026-09-15", "Lip swelling after shrimp. Avoiding shellfish since."),
]


def hl7(message_id: str, mrn: str, collected: str, results: list[tuple[str, float]], birth_date: str | None = None) -> str:
    name, born = PATIENTS[mrn]
    first, last = name.split()
    day = collected.replace("-", "")
    lines = [
        f"MSH|^~\\&|LAB|REFERENCE|CLINIC|ALLERGY|{day}0900||ORU^R01|{message_id}|P|2.5.1",
        f"PID|1||{mrn}^^^CLINIC||{last}^{first}||{(birth_date or born).replace('-', '')}",
        f"OBR|1|||IGE^Specific IgE panel|||{day}",
    ]
    lines += [f"OBX|{i}|NM|{code}^specific IgE^L||{value}|kU/L|<0.35|||F" for i, (code, value) in enumerate(results, 1)]
    return "\n".join(lines)


def fhir(message_id: str, mrn: str, collected: str, results: list[tuple[str, float]]) -> str:
    entries = [{"resource": {"resourceType": "Patient", "identifier": [{"value": mrn}], "birthDate": PATIENTS[mrn][1]}}]
    for code, value in results:
        entries.append(
            {
                "resource": {
                    "resourceType": "Observation",
                    "status": "final",
                    "code": {"coding": [{"code": code}]},
                    "effectiveDateTime": collected,
                    "valueQuantity": {"value": value, "unit": "kU/L"},
                }
            }
        )
    return json.dumps({"resourceType": "Bundle", "type": "message", "identifier": {"value": message_id}, "entry": entries})


HISTORY = [
    hl7("LAB-0901", "MRN-1001", "2025-11-12", [("f13", 4.1), ("f1", 6.8), ("f2", 0.2)]),
    fhir("LAB-0902", "MRN-1002", "2026-10-20", [("g6", 22.4), ("e1", 8.9), ("d1", 0.5), ("e5", 0.1)]),
]


def batch() -> list[str]:
    peanut = hl7("LAB-1001", "MRN-1001", "2026-12-18", [("f13", 19.6), ("f1", 2.3), ("f202", 0.9)])
    return [
        peanut,
        fhir("LAB-1002", "MRN-1002", "2026-12-18", [("t3", 41.0), ("m6", 0.2), ("e1", 12.7)]),
        peanut,
        hl7("LAB-1003", "MRN-1001", "2026-12-18", [("f256", 1.8)]),
        hl7("LAB-1004", "MRN-1003", "2026-12-18", [("f24", 27.3)], birth_date="1991-11-03"),
        fhir("LAB-1005", "MRN-1003", "2026-12-18", [("d1", 5.2), ("f24", 27.3)]),
    ]
