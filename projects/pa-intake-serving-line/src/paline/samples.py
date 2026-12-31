"""Every member, code and request here is made up."""


def edi(ref, member, cpt, icd, urgent="R"):
    return f"ST*278*0001~REF*BB*{ref}~NM1*IL*{member}~UM*{urgent}~SV1*HC:{cpt}~HI*ABK:{icd}~SE*7*0001~\n"


def row(ref, member, cpt, icd, urgent="R"):
    return f"D{ref:<10}{member:<7}{cpt:<5}{icd:<8}{urgent}\n"


def fax(ref, member, cpt, icd, note, priority="Standard"):
    return f"FAX - PRIOR AUTHORIZATION REQUEST\nRequest #: {ref}\nPatient: Sample Person\nMember ID: {member}\nProcedure code: {cpt}\nDiagnosis: {icd}\nPriority: {priority}\nClinical note: {note}\n"


def new_layout(ref, member, cpt, icd):
    """The same facts after a sender changed its form: the labels are gone."""
    return f"AUTH INTAKE v2\n{ref} / {member}\nservice {cpt} for dx {icd}\nrouting normal\n"


SAMPLES = {
    "edi": edi("PA-10001", "M100001", "97110", "M54.50") + edi("PA-10002", "M100002", "27447", "M17.11", "U") + edi("PA-10003", "M100003", "93306", "I50.9"),
    "mainframe": row("PA-20001", "M200001", "72148", "M51.26") + row("PA-20002", "M200002", "70553", "M25.561") + row("PA-20003", "M200003", "97110", "S83.242") + "T0003\n",
    "fax": fax("PA-30001", "M300001", "64483", "M54.16", "Leg pain 8 weeks, therapy tried. Call 555-010-4477. DOB 3/4/1951.", "Urgent"),
}
BAD_TRAILER = row("PA-20009", "M200009", "97110", "M54.50") + "T0002\n"
DRIFT = [new_layout("PA-40001", "M400001", "97110", "M54.50"), new_layout("PA-40002", "M400002", "93306", "I10.0"), new_layout("PA-40003", "M400003", "72148", "M51.26")]
OUTAGE = edi("PA-50001", "M500001", "97110", "M54.50") + edi("PA-50002", "M500002", "93306", "I50.9") + edi("PA-50003", "M500003", "72148", "M51.26")
