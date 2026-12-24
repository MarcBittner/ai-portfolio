"""Invented clinics, patients and authorizations."""

from datetime import date, timedelta

PROCEDURES = {
    "36475": "Radiofrequency ablation",
    "36478": "Laser ablation",
    "36482": "Adhesive closure",
    "36465": "Foam sclerotherapy",
}

STANDARD = {
    "intake": "Online forms before the visit",
    "ultrasound": "Structured reflux study template",
    "conservative": "Compression therapy trial recorded before auth request",
    "auth": "Central team submits prior authorizations",
    "note": "Procedure note signed the same day",
    "charge": "Charges released from the signed note",
}
STEP_NAMES = {
    "intake": "Intake",
    "ultrasound": "Ultrasound documentation",
    "conservative": "Conservative therapy",
    "auth": "Prior authorization",
    "note": "Procedure note",
    "charge": "Charge capture",
}

TEST_SCRIPTS = {
    "schedule": "Book a consult and an ultrasound on one day",
    "ultrasound": "Reflux study flows into the procedure order",
    "auth": "Authorization number prints on the claim",
    "claim": "Clearinghouse accepts a test claim",
    "portal": "Patient gets forms and reminders",
}

RECORD_KINDS = {"patients": "Patient charts", "appointments": "Future appointments", "studies": "Ultrasound studies"}

# name, wave, records, failed tests, untrained providers, workflow variations, procedure problems
CLINICS = [
    ("Alder Creek", 1, {"appointments": 14}, ["claim"], ["Dr. Okafor"], {"auth": "Front desk submits authorizations"},
     ["not_carried", "expires", None, None, "missing"]),
    ("Birch Hollow", 1, {}, [], [], {}, ["not_carried", None, None, None]),
    ("Cedar Point", 1, {}, [], [], {}, [None, None, None, None]),
    ("Dover Mills", 1, {"studies": 9}, ["ultrasound"], [], {"ultrasound": "Free-text reflux note"},
     [None, "wrong_code", None]),
    ("Elm Station", 2, {}, ["portal"], ["Dr. Varga", "Dr. Lind"], {"intake": "Paper forms at check-in"},
     ["missing", None, None]),
    ("Fern Ridge", 2, {"patients": 31}, [], ["Dr. Haddad"], {}, [None, None, "expires", None]),
]
WAVES = {1: date(2027, 2, 1), 2: date(2027, 3, 1)}
PATIENTS = ["R. Ames", "J. Boyd", "M. Cruz", "T. Dunn", "L. Egan", "S. Frye", "P. Gale", "N. Hart", "K. Ives",
            "D. Jung", "C. Knox", "A. Lamb", "E. Moss", "B. Nash", "H. Ortiz", "V. Pike", "G. Quinn", "F. Reyes",
            "W. Sato", "O. Tran", "I. Ueda", "Y. Vale", "Z. Webb"]


def build():
    clinics, procedures, names = [], [], iter(PATIENTS)
    for index, (name, wave, gaps, failed, untrained, variations, problems) in enumerate(CLINICS):
        cid = name.lower().replace(" ", "-")
        legacy = {"patients": 4200 + 310 * index, "appointments": 380 + 17 * index, "studies": 1900 + 120 * index}
        clinics.append({
            "id": cid,
            "name": name,
            "wave": wave,
            "live": False,
            "legacy": legacy,
            "loaded": {k: v - gaps.get(k, 0) for k, v in legacy.items()},
            "tests": {k: k not in failed for k in TEST_SCRIPTS},
            "untrained": list(untrained),
            "workflows": {k: {"practice": variations.get(k, v), "exception": None} for k, v in STANDARD.items()},
        })
        for n, problem in enumerate(problems):
            day = WAVES[wave] + timedelta(days=(n * 3) % 12)
            code = list(PROCEDURES)[(index + n) % 4]
            auth = {
                "number": f"PA-{index + 1}{n + 1:02d}{code[-2:]}",
                "code": code,
                "expires": day + timedelta(days=45),
                "carried": True,
            }
            if problem == "not_carried":
                auth["carried"] = False
            elif problem == "expires":
                auth["expires"] = day - timedelta(days=4)
            elif problem == "wrong_code":
                auth["code"] = list(PROCEDURES)[(index + n + 1) % 4]
            elif problem == "missing":
                auth = None
            procedures.append({
                "id": f"{cid}-{n + 1}",
                "clinic": cid,
                "patient": next(names),
                "code": code,
                "date": day,
                "auth": auth,
                "moved": False,
            })
    return {"clinics": {c["id"]: c for c in clinics}, "procedures": {p["id"]: p for p in procedures}, "log": []}
