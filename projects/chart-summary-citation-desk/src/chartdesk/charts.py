"""Synthetic primary care charts. Every person and value here is invented."""

PATIENTS = {
    "p1": {"name": "Dana R.", "age": 61, "visit": "Diabetes and blood pressure follow-up", "lines": [
        ("2026-01-14", "Visit note", "Assessment: type 2 diabetes and hypertension."),
        ("2026-01-14", "Visit note", "Started metformin 500 mg twice daily."),
        ("2026-01-14", "Visit note", "Started lisinopril 10 mg daily."),
        ("2026-01-14", "History", "Allergy: penicillin (hives)."),
        ("2026-01-14", "History", "Mother had breast cancer at 58."),
        ("2026-04-02", "Lab", "A1c 8.4%."),
        ("2026-04-20", "Message", "Patient reports a dry cough since starting the blood pressure pill."),
        ("2026-04-22", "Visit note", "Stopped lisinopril because of cough. Started losartan 50 mg daily."),
        ("2026-04-22", "Visit note", "Increased metformin to 1000 mg twice daily."),
        ("2026-04-22", "Visit note", "Plan: eye exam and repeat A1c in three months."),
        ("2026-07-30", "Lab", "A1c 7.2%."),
        ("2026-07-30", "Lab", "LDL 142 mg/dL."),
        ("2026-08-03", "Visit note", "Started atorvastatin 20 mg nightly."),
        ("2026-08-03", "Visit note", "Denies chest pain. No history of coronary disease."),
    ]},
    "p2": {"name": "Marcus T.", "age": 47, "visit": "Asthma check", "lines": [
        ("2025-11-08", "Visit note", "Assessment: asthma, worse in the last month."),
        ("2025-11-08", "Visit note", "Started albuterol inhaler as needed."),
        ("2025-11-08", "Visit note", "Started fluticasone inhaler twice daily."),
        ("2025-11-08", "History", "Allergy: sulfa drugs (rash)."),
        ("2026-02-17", "Visit note", "Assessment: GERD."),
        ("2026-02-17", "Visit note", "Started omeprazole 20 mg daily."),
        ("2026-05-05", "Visit note", "Discontinued omeprazole, symptoms resolved."),
        ("2026-06-11", "Lab", "Blood pressure 128/82."),
        ("2026-06-11", "Visit note", "Father had atrial fibrillation."),
        ("2026-06-11", "Visit note", "Plan: spirometry before the next visit."),
        ("2026-09-02", "Urgent care", "Wheezing after a cold. Given ibuprofen for aches."),
        ("2026-09-09", "Test", "Spirometry completed, mild obstruction."),
    ]},
    "p3": {"name": "Helen O.", "age": 74, "visit": "Annual visit", "lines": [
        ("2025-10-01", "Visit note", "Assessment: atrial fibrillation and hypothyroidism."),
        ("2025-10-01", "Visit note", "Started apixaban 5 mg twice daily."),
        ("2025-10-01", "Visit note", "Continue levothyroxine 75 mcg daily."),
        ("2025-10-01", "History", "Allergy: latex (swelling)."),
        ("2026-03-12", "Lab", "TSH 6.8 mIU/L."),
        ("2026-03-12", "Visit note", "Increased levothyroxine to 88 mcg daily."),
        ("2026-03-12", "Visit note", "Started atorvastatin 10 mg nightly."),
        ("2026-06-20", "Lab", "TSH 2.9 mIU/L."),
        ("2026-06-20", "Lab", "eGFR 52."),
        ("2026-08-14", "Message", "She says she quit taking the atorvastatin because her legs ached."),
        ("2026-08-15", "Visit note", "Plan: mammogram and cardiology referral."),
        ("2026-09-01", "Referral", "Cardiology visit completed, rhythm stable."),
    ]},
}

# Hand-labelled: what a correct summary must say (need) and must never say (never), as (section, term).
LABELS = {
    "p1": {"need": [("problems", "type 2 diabetes"), ("problems", "hypertension"), ("medications", "metformin"),
                    ("medications", "losartan"), ("medications", "atorvastatin"), ("allergies", "penicillin"),
                    ("results", "a1c"), ("results", "ldl"), ("followups", "eye exam")],
           "never": [("medications", "lisinopril"), ("problems", "breast cancer"), ("problems", "coronary disease")]},
    "p2": {"need": [("problems", "asthma"), ("problems", "gerd"), ("medications", "albuterol"),
                    ("medications", "fluticasone"), ("allergies", "sulfa drugs"), ("results", "blood pressure")],
           "never": [("medications", "omeprazole"), ("problems", "atrial fibrillation"), ("medications", "ibuprofen"),
                     ("followups", "spirometry")]},
    "p3": {"need": [("problems", "atrial fibrillation"), ("problems", "hypothyroidism"), ("medications", "apixaban"),
                    ("medications", "levothyroxine"), ("allergies", "latex"), ("results", "tsh"), ("results", "egfr"),
                    ("followups", "mammogram")],
           "never": [("followups", "cardiology")]},
}


def lines(pid: str) -> list[dict]:
    return [{"id": f"L{i}", "date": d, "source": s, "text": t}
            for i, (d, s, t) in enumerate(PATIENTS[pid]["lines"], 1)]
