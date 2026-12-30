"""Invented referral packets with the faults of faxed and scanned paper. Every person and value is made up."""

# page: (id, date, kind, lines)
PACKETS = {
    "a": {
        "name": "Patient A (made up), 71, cardiology referral",
        "pages": [
            ("p1", "2026-11-18", "Referral letter (fax)", [
                "REFERRAL to Cardiology. Reason for referral: new atrial fibriIlation with shortness of breath on stairs.",
                "Referring clinician: family medicine. Urgency: routine, to be seen within 4 weeks.",
                "lnsurance member ID: QX-4471-0932.",
            ]),
            ("p2", "2026-09-02", "Old medication list (scan)", [
                "MEDICATIONS as of this visit:",
                "Anticoagulant: wartarin 5 mg daily, INR checked monthly.",
                "Metoprolol 25 mg twice daily. Lisinopril 10 mg daily.",
                "ALLERGIES: NKDA.",
            ]),
            ("p3", "2026-11-10", "Discharge summary", [
                "Warfarin STOPPED on discharge after labile INR.",
                "Start apixaban 5 mg twice daily for stroke prevention.",
                "New allergy recorded this admission: penicillin (hives).",
                "Follow-up: cardiology clinic and repeat BMP in 2 weeks.",
            ]),
            ("p4", "2026-11-11", "Lab report", [
                "eGFR 52 mL/min/1.73m2 (low). Creatinine 1.3 mg/dL.",
                "Hemoglobin A1c 7.4 %. Potassium 4.1 mmol/L.",
                "TSH result pending at time of print.",
            ]),
            ("p5", "2026-11-18", "Intake note (handwritten, typed by OCR)", [
                "Smokin9 status: former smoker, quit 2011.",
                "Family history: mother had penicillin allergy and a stroke.",
                "Pt asks about cost of the new bIood thinner.",
            ]),
        ],
    },
    "b": {
        "name": "Patient B (made up), 58, nephrology referral",
        "pages": [
            ("p1", "2026-12-03", "Referral letter (fax)", [
                "Referral to Nephrology. Reason for referraI: falling kidney function over 6 months.",
                "Please see within 2 weeks. Mem6er ID on file: LM-2208-5514.",
            ]),
            ("p2", "2026-06-14", "Lab report (old)", [
                "eGFR 61 mL/min/1.73m2. Hemoglobin A1c 8.9 %.",
                "Potassium 4.4 mmol/L.",
            ]),
            ("p3", "2026-11-29", "Lab report", [
                "e GFR 38 mL/min/1.73m2 (low).",
                "HbAlc 8.l % today. Potassium 5.3 mmol/L (high).",
                "Urine albumin/creatinine ratio 420 mg/g.",
            ]),
            ("p4", "2026-11-29", "Progress note", [
                "Ibuprofen STOPPED today because of kidney function.",
                "Continue metformin 500 mg twice daily; losartan 50 mg daily.",
                "No anticoagulant. Aspirin 81 mg daily.",
                "Recheck labs and follow-up in 6 weeks.",
            ]),
            ("p5", "2026-12-03", "Intake form (scan)", [
                "A11ergies: sulfa drugs (rash).",
                "Tobacco: current smoker, about 10 cigarettes a day.",
            ]),
        ],
    },
}

QUESTIONS = {
    "reason": "Why was the patient referred?",
    "thinner": "Which blood thinner is the patient on now?",
    "allergy": "What allergies does the patient have?",
    "a1c": "What is the latest A1c?",
    "egfr": "What is the latest kidney function (eGFR)?",
    "followup": "When is follow-up due?",
    "member": "What is the insurance member ID?",
    "smoking": "Does the patient smoke?",
}

# Labelled by hand: the line that answers, and the value it must give. A line id is page.number.
GOLD = {
    "a": {
        "reason": ("p1.1", "new atrial fibrillation with shortness of breath on stairs"),
        "thinner": ("p3.2", "apixaban"),
        "allergy": ("p3.3", "penicillin"),
        "a1c": ("p4.2", "7.4"),
        "egfr": ("p4.1", "52"),
        "followup": ("p3.4", "2 weeks"),
        "member": ("p1.3", "QX-4471-0932"),
        "smoking": ("p5.1", "former"),
    },
    "b": {
        "reason": ("p1.1", "falling kidney function over 6 months"),
        "thinner": ("p4.3", "none"),
        "allergy": ("p5.1", "sulfa"),
        "a1c": ("p3.2", "8.1"),
        "egfr": ("p3.1", "38"),
        "followup": ("p4.4", "6 weeks"),
        "member": ("p1.2", "LM-2208-5514"),
        "smoking": ("p5.2", "current"),
    },
}
