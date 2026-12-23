"""Invented source files, in the three shapes a chart usually arrives in: notes, a lab feed and a medication list."""

USERS = {
    "rivera": {"name": "Dr. Rivera", "role": "physician", "practice": "lakeside"},
    "cho": {"name": "M. Cho", "role": "coordinator", "practice": "lakeside"},
    "billing": {"name": "Billing clerk", "role": "billing", "practice": "lakeside"},
    "okafor": {"name": "Dr. Okafor", "role": "physician", "practice": "hillcrest"},
}

PRACTICES = {"lakeside": "Lakeside Family Practice", "hillcrest": "Hillcrest Medical Group"}

PATIENTS = [
    {"id": "p1", "practice": "lakeside", "name": "Alma Reyes", "dob": "1954-03-11", "mrn": "LK-40817",
     "phone": "555-201-7788", "age": 72, "visit": "Today 09:20", "problems": ["htn"]},
    {"id": "p2", "practice": "lakeside", "name": "Bruno Haas", "dob": "1961-09-02", "mrn": "LK-22954",
     "phone": "555-318-0042", "age": 65, "visit": "Today 10:00", "problems": ["copd"]},
    {"id": "p3", "practice": "lakeside", "name": "Celia Marsh", "dob": "1948-12-30", "mrn": "LK-71203",
     "phone": "555-640-1190", "age": 77, "visit": "Today 10:40", "problems": []},
    {"id": "p4", "practice": "lakeside", "name": "Dov Lerner", "dob": "1970-06-18", "mrn": "LK-55630",
     "phone": "555-702-3315", "age": 56, "visit": "Today 11:20", "problems": []},
    {"id": "p5", "practice": "hillcrest", "name": "Esme Adeyemi", "dob": "1958-01-25", "mrn": "HC-10388",
     "phone": "555-889-2204", "age": 68, "visit": "Today 09:00", "problems": []},
]

NOTES = [
    ("p1", "2026-05-04", "Progress note", """Patient Alma Reyes, DOB 1954-03-11, MRN LK-40817.
HPI: Tired in the afternoons. Home blood pressure near 138/84.
Social: Lives alone. Call 555-201-7788 for results.
Family history: Sister with type 2 diabetes.
Plan: Repeat basic metabolic panel in three months."""),
    ("p1", "2026-10-19", "Progress note", """HPI: Ankles puffy by evening. Takes ibuprofen most days for knee pain.
Assessment: Blood pressure fair. Kidney numbers lower again, discuss next visit.
Plan: Stop regular ibuprofen. Recheck creatinine."""),
    ("p2", "2026-03-22", "Progress note", """HPI: COPD stable on inhaler. No chest pain.
Assessment: COPD, continue tiotropium.
Plan: Flu shot given."""),
    ("p2", "2026-11-12", "Hospital discharge summary", """Admitted for shortness of breath, Bruno Haas, MRN LK-22954.
Echocardiogram: ejection fraction 35 percent, global hypokinesis.
Discharge diagnosis: Acute on chronic systolic heart failure.
Discharge medications: furosemide, lisinopril, metoprolol succinate.
Follow up with primary care in two weeks."""),
    ("p3", "2026-08-14", "Progress note", """HPI: Celia Marsh reports palpitations twice this month.
Exam: Irregularly irregular rhythm.
ECG: atrial fibrillation, rate 96.
Plan: Start apixaban. Discussed stroke risk."""),
    ("p3", "2026-11-03", "Progress note", """HPI: Feels well on apixaban. No bleeding.
Denies low mood. No history of diabetes."""),
    ("p4", "2026-06-09", "Progress note", """HPI: Dov Lerner asks about diabetes screening.
Family history: Father with heart failure. Mother with atrial fibrillation.
Assessment: Rule out diabetes. Order hemoglobin A1c."""),
    ("p4", "2026-09-30", "Patient message", """My brother has COPD and I used to smoke. Should I be tested?"""),
    ("p5", "2026-10-01", "Progress note", """HPI: Esme Adeyemi, DOB 1958-01-25, more thirsty lately.
Assessment: Glucose high on two draws.
Plan: Start metformin. Dietitian referral."""),
]

# date, patient, test code as the lab sends it, value, unit. The feed repeats a row and mixes test names.
LAB_FEED = """2026-05-06,p1,EGFR,52,mL/min/1.73m2
2026-09-18,p1,eGFR (CKD-EPI),47,mL/min/1.73m2
2026-09-18,p1,eGFR (CKD-EPI),47,mL/min/1.73m2
2026-05-06,p1,HBA1C,5.6,%
2026-11-12,p2,BNP,940,pg/mL
2026-11-03,p3,A1c,5.4,%
2026-07-02,p4,A1c,5.5,%
2026-07-02,p4,eGFR,88,mL/min/1.73m2
2026-06-15,p5,Hemoglobin A1c,7.4,%
2026-09-28,p5,HBA1C,7.9,%"""

MED_LISTS = [
    ("p1", "2026-10-19", ["amlodipine 5 mg daily", "ibuprofen 400 mg as needed (stopped 2026-10-19)"]),
    ("p2", "2026-11-14", ["tiotropium inhaler daily", "furosemide 40 mg daily", "lisinopril 10 mg daily",
                          "metoprolol succinate 25 mg daily"]),
    ("p3", "2026-11-03", ["apixaban 5 mg twice daily"]),
    ("p4", "2026-09-30", ["loratadine 10 mg daily"]),
    ("p5", "2026-10-01", ["metformin 500 mg twice daily"]),
]
