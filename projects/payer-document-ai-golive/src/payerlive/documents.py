"""Invented prior authorization documents for an invented health plan."""

PLAN = "Lakeshore Mutual Health Plan"

# Member id -> (name, coverage start)
MEMBERS = {
    "LMH-440128": ("Dana Whitlock", "2026-01-01"),
    "LMH-518802": ("Priya Raman", "2026-01-01"),
    "LMH-603377": ("Marcus Bell", "2026-07-01"),
    "LMH-291045": ("Elena Sorto", "2025-03-01"),
    "LMH-775310": ("Howard Kim", "2026-01-01"),
    "LMH-102964": ("Rosa Delgado", "2024-09-01"),
}


def _doc(doc_id, kind, text, member_id, member_name, dob, cpt, icd10, service_date, npi):
    truth = {"member_id": member_id, "member_name": member_name, "dob": dob, "cpt": cpt,
             "icd10": icd10, "service_date": service_date, "npi": npi}
    return {"id": doc_id, "kind": kind, "text": text, "truth": truth}


INBOX = [
    _doc("PA-7001", "Faxed request", """PRIOR AUTHORIZATION REQUEST  (fax, 2 pages)
From: Northgate Imaging Associates, 2200 Harbor Rd, Dallas TX 75201
Patient: Dana Whitlock     DOB: 04/11/1981
Member ID: LMH-440128
Ordering NPI: 1497758544
Requested service: MRI lumbar spine without contrast, CPT 72148
Diagnosis: M54.16 radiculopathy, lumbar region
Date of service: 01/12/2027
Clinical note: 8 weeks of physical therapy without improvement.""",
         "LMH-440128", "Dana Whitlock", "1981-04-11", "72148", "M54.16", "2027-01-12", "1497758544"),
    _doc("PA-7002", "Portal upload", """Authorization request - Cedar Valley Orthopedics
Member: Priya Raman
Member #: LMH-518802
Date of birth: September 3, 1990
Provider NPI 1215930367
Procedure code 29881 (knee arthroscopy with meniscectomy)
ICD-10: S83.241A
Scheduled for January 21, 2027""",
         "LMH-518802", "Priya Raman", "1990-09-03", "29881", "S83.241A", "2027-01-21", "1215930367"),
    _doc("PA-7003", "Faxed request", """REQUEST FOR PRIOR AUTHORIZATION
Suite 40, Plano TX 75024
Patient: Marcus Bell     DOB: 12/19/1975
Member ID: LMH-603377
NPI: 1083697452
CPT 45380 colonoscopy with biopsy
Dx K63.5
Date of service: 05/02/2026""",
         "LMH-603377", "Marcus Bell", "1975-12-19", "45380", "K63.5", "2026-05-02", "1083697452"),
    _doc("PA-7004", "Email attachment", """Prior auth - sleep study
Patient: Elena Sorto  DOB 1968-02-27
Subscriber number LMH-291045
Referring provider NPI: 1366482997
CPT code: 95810
Diagnosis code: G47.33
Requested date: 2027-01-08""",
         "LMH-291045", "Elena Sorto", "1968-02-27", "95810", "G47.33", "2027-01-08", "1366482997"),
    _doc("PA-7005", "Faxed request", """PRIOR AUTHORIZATION REQUEST
Fax ref 88213, Richardson TX 75080
Patient: Howard Kim     DOB: 07/30/1959
Member ID: LMH-775310
Ordering NPI: 1902846306
CPT 93306 echocardiogram, complete
Diagnosis: R01.1
Date of service: 01/15/2027""",
         "LMH-775310", "Howard Kim", "1959-07-30", "93306", "R01.1", "2027-01-15", "1902846306"),
    _doc("PA-7006", "Portal upload", """Authorization request
Member: Rosa Delgado
Member #: LMH-102964
Date of birth: March 14, 1987
Provider NPI 1548273615
Procedure code 70553 (MRI brain with and without contrast)
ICD-10: G43.709
Scheduled for February 2, 2027""",
         "LMH-102964", "Rosa Delgado", "1987-03-14", "70553", "G43.709", "2027-02-02", "1548273615"),
]
