"""One invented clinic. Every name, number and result is made up."""

from .hl7 import build

SITE = "Lakeside Family Clinic (invented)"

# code, name, unit, abnormal below, abnormal above, urgent below, urgent above
TESTS = [
    ("K", "Potassium", "mmol/L", 3.5, 5.1, 3.0, 6.0),
    ("NA", "Sodium", "mmol/L", 135, 145, 125, 155),
    ("GLU", "Glucose", "mg/dL", 70, 99, 55, 300),
    ("HGB", "Haemoglobin", "g/dL", 12.0, 17.5, 7.0, 20.0),
    ("CREA", "Creatinine", "mg/dL", 0.6, 1.3, 0.2, 4.0),
    ("TSH", "Thyroid hormone (TSH)", "mIU/L", 0.4, 4.5, 0.01, 50),
]
CLINICIANS = {"D101": "Dr. A. Rivera", "D102": "Dr. P. Shah", "D103": "NP J. Okafor"}
NEW_CLINICIAN = ("D117", "Dr. M. Lindqvist")
LOCAL_ALIAS = ("KSER", "K")
MMOL_TO_MGDL = 18.0
PATIENTS = {f"LF{n}" for n in range(1001, 1013)}

# control id, patient, order, clinician, code, value, unit, flag, status, where it must end up
_ROWS = [
    ("M01", "LF1001", "O501", "D101", "NA", "140", "mmol/L", "", "F", "routine"),
    ("M02", "LF1002", "O502", "D102", "KSER", "6.6", "mmol/L", "HH", "F", "urgent"),
    ("M03", "LF1003", "O503", "D101", "HGB", "13.8", "g/dL", "", "F", "routine"),
    ("M04", "LF1004", "O504", "D103", "K", "6.4", "mmol/L", "", "F", "urgent"),
    ("M05", "LF1005", "O505", "D102", "GLU", "22.5", "mmol/L", "", "F", "urgent"),
    ("M06", "LF1006", "O506", "D117", "HGB", "6.4", "g/dL", "LL", "F", "urgent"),
    ("M07", "LF1007", "O507", "D101", "TSH", "7.9", "mIU/L", "H", "F", "review"),
    ("M08", "LF1008", "O508", "D103", "CREA", "0.9", "mg/dL", "", "F", "routine"),
    ("M07", "LF1007", "O507", "D101", "TSH", "7.9", "mIU/L", "H", "F", "skipped"),
    ("M09", "LF1009", "O509", "D102", "NA", "122", "mmol/L", "", "F", "replaced"),
    ("M10", "LF1009", "O509", "D102", "NA", "138", "mmol/L", "", "C", "routine"),
    ("M11", "LF9999", "O510", "D101", "GLU", "91", "mg/dL", "", "F", "held"),
    ("M12", "LF1010", "O511", "D103", "KSER", "4.2", "mmol/L", "", "F", "routine"),
    ("M13", "LF1011", "O512", "D117", "CREA", "1.9", "mg/dL", "H", "F", "review"),
]
MESSAGES = [build(*row[:9]) for row in _ROWS]
EXPECTED = [row[9] for row in _ROWS]

EXAMPLE = build("T1", "LF1012", "O900", "D101", "K", "2.8", "mmol/L", "", "F")
