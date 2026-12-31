"""Made-up feeds and labelled questions. No record here describes a real person."""

PATIENTS = {"P-104": "Patient A", "P-221": "Patient B", "P-387": "Patient C"}

ROLES = {
    "clinician": ("lab", "note", "visit"),
    "billing": ("claim", "visit"),
    "marketing": ("campaign",),
}

TODAY = "20261230"


def _oru(ctl, mrn, date, code, name, value, unit, flag=""):
    return (
        f"MSH|^~\\&|LAB|MADEUPLAB|EHR|CLINIC|{date}0900||ORU^R01|{ctl}|P|2.5.1\n"
        f"PID|1||{mrn}^^^MRN\n"
        f"OBR|1|||{code}^{name}|||{date}\n"
        f"OBX|1|NM|{code}^{name}||{value}|{unit}||{flag}|||F"
    )


HL7 = [
    _oru("LAB-001", "P-104", "20261102", "4548-4", "Hemoglobin A1c", "8.4", "%", "H"),
    _oru("LAB-002", "P-104", "20260405", "4548-4", "Hemoglobin A1c", "7.1", "%", "H"),
    _oru("LAB-003", "P-221", "20261211", "2823-3", "Potassium", "5.9", "mmol/L", "H"),
    _oru("LAB-003", "P-221", "20261211", "2823-3", "Potassium", "5.9", "mmol/L", "H"),
    _oru("LAB-004", "P-387", "20261120", "2339-0", "Glucose", "182", "", "H"),
    _oru("LAB-005", "P-999", "20261120", "2339-0", "Glucose", "91", "mg/dL"),
    _oru("LAB-006", "P-387", "20271115", "718-7", "Hemoglobin", "9.0", "g/dL", "L"),
]

FHIR = [
    {"resourceType": "Encounter", "id": "ENC-31", "subject": {"reference": "Patient/P-104"},
     "period": {"start": "2026-11-09"}, "type": [{"text": "Diabetes follow-up visit"}],
     "reasonCode": [{"text": "A1c above goal, review of medication"}]},
    {"resourceType": "Encounter", "id": "ENC-32", "subject": {"reference": "Patient/P-221"},
     "period": {"start": "2026-12-14"}, "type": [{"text": "Kidney function follow-up visit"}],
     "reasonCode": [{"text": "High potassium on recent blood test"}]},
    {"resourceType": "Encounter", "id": "ENC-33", "subject": {"reference": "Patient/P-387"},
     "type": [{"text": "Telehealth visit"}], "reasonCode": [{"text": "Cough"}]},
]

CCDA = [
    """<document id="NOTE-7" patient="P-104" date="20261109">
<section title="Assessment">Type 2 diabetes, not at goal. A1c rose from 7.1 to 8.4 percent since April.</section>
<section title="Plan">Increase metformin to 1000 mg twice daily. Repeat A1c in three months. Dietitian referral.</section>
<section title="Allergies">Penicillin causes hives. No other known drug allergies.</section>
</document>""",
    """<document id="NOTE-8" patient="P-221" date="20261214">
<section title="Assessment">Raised potassium, likely from lisinopril with reduced kidney function.</section>
<section title="Plan">Stop lisinopril. Start amlodipine 5 mg daily. Recheck potassium in one week.</section>
<section title="Allergies">No known drug allergies.</section>
</document>""",
]

X12 = [
    "NM1*IL*1*****MI*P-104~CLM*CLM-7001*225~HI*ABK:E119~DTP*472*D8*20261109~SV1*HC:99214*150~SV1*HC:83036*75~",
    "NM1*IL*1*****MI*P-221~CLM*CLM-7002*180~HI*ABK:E875~DTP*472*D8*20261214~SV1*HC:99213*130~SV1*HC:84132*50~",
    "NM1*IL*1*****MI*P-387~CLM*CLM-7003*400~HI*ABK:R059~DTP*472*D8*20261201~SV1*HC:99441*90~",
]

CAMPAIGN = [
    {"id": "CMP-1", "date": "20261115", "name": "Diabetes education class invitation", "sent": 410,
     "opened": 196, "booked": 23},
    {"id": "CMP-2", "date": "20261201", "name": "Flu shot reminder", "sent": 1200, "opened": 540, "booked": 88},
]

# (question, role, patient, record that must answer, words the answer must hold; None = it must say it has no source)
QUESTIONS = [
    ("What is the latest A1c result?", "clinician", "P-104", "LAB-001", "8.4"),
    ("What was the plan for metformin?", "clinician", "P-104", "NOTE-7", "1000 mg"),
    ("Does the patient have any drug allergies?", "clinician", "P-104", "NOTE-7", "Penicillin causes hives"),
    ("What was the potassium value?", "clinician", "P-221", "LAB-003", "5.9"),
    ("Why was lisinopril stopped?", "clinician", "P-221", "NOTE-8", "Stop lisinopril"),
    ("When was the kidney follow-up visit?", "clinician", "P-221", "ENC-32", "2026-12-14"),
    ("What was billed on the claim for the diabetes visit?", "billing", "P-104", "CLM-7001", "225"),
    ("What diagnosis code is on the claim?", "billing", "P-221", "CLM-7002", "E875"),
    ("How many people booked after the flu shot reminder?", "marketing", "", "CMP-2", "booked 88"),
    ("What is the latest A1c result?", "marketing", "P-104", None, None),
    ("What was the plan for metformin?", "billing", "P-104", None, None),
    ("What is the glucose value?", "clinician", "P-387", None, None),
    ("What is the hemoglobin value?", "clinician", "P-387", None, None),
]
