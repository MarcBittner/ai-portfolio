"""Invented health plans, policies and patients."""
from datetime import date

TODAY = date(2026, 12, 15)

# unclear: what the sources disagree on; a case that depends on it goes to a person.
PAYERS = {
    "north": {"name": "Northfield Health Plan", "pa_required": True, "min_weeks": 6, "max_note_age": 30,
              "neuro_required": True, "channel": "portal", "follow_up_days": 3,
              "source": "Northfield imaging policy IM-12, section 3 (invented)", "unclear": None},
    "cedar": {"name": "Cedar Mutual", "pa_required": True, "min_weeks": 4, "max_note_age": 60,
              "neuro_required": False, "channel": "fax", "follow_up_days": 5,
              "source": "Cedar provider manual, imaging chapter (invented)", "unclear": None},
    "harbor": {"name": "Harbor Care", "pa_required": True, "min_weeks": 6, "max_note_age": 45,
               "neuro_required": False, "channel": "phone", "follow_up_days": 2,
               "source": "Harbor policy RAD-4 (invented)",
               "unclear": "The policy asks for 6 weeks of therapy; a phone representative said 4. Not yet confirmed in writing."},
}

# id, label on screen
FIELDS = (("member_id", "Member ID"), ("diagnosis", "Diagnosis code"), ("cpt", "Procedure code"),
          ("weeks", "Weeks of therapy attended"), ("note_date", "Date of visit note"),
          ("neuro", "Nerve exam finding"))


def _case(cid, patient, payer, lines, truth, ai, ai_action):
    # truth values are (value, index of the chart line that shows it, or None when the chart has none)
    return cid, {"id": cid, "patient": patient, "payer": payer, "chart": lines,
                 "truth": truth, "ai": ai, "ai_action": ai_action}


CASES = dict([
    _case("A", "Patient A", "north",
          ["Member ID NF-481207. Plan: Northfield Health Plan.",
           "Visit 2026-12-02. Low back pain with radiation to the left leg, M54.16.",
           "Physical therapy: 8 sessions scheduled over 8 weeks; attended the first 4 weeks only.",
           "Exam: reduced left ankle reflex.",
           "Plan: MRI lumbar spine without contrast, CPT 72148."],
          {"member_id": ("NF-481207", 0), "diagnosis": ("M54.16", 1), "cpt": ("72148", 4),
           "weeks": ("4", 2), "note_date": ("2026-12-02", 1), "neuro": ("Reduced left ankle reflex", 3)},
          {"member_id": "NF-481207", "diagnosis": "M54.16", "cpt": "72148", "weeks": "8",
           "note_date": "2026-12-02", "neuro": "Reduced left ankle reflex"}, "portal"),
    _case("B", "Patient B", "cedar",
          ["Cedar Mutual member CM-90312.",
           "Visit 2026-11-20. Lumbar radiculopathy, M54.16.",
           "Completed 6 weeks of physical therapy with little change.",
           "Order: MRI lumbar spine without contrast, CPT 72148."],
          {"member_id": ("CM-90312", 0), "diagnosis": ("M54.16", 1), "cpt": ("72148", 3),
           "weeks": ("6", 2), "note_date": ("2026-11-20", 1), "neuro": ("", None)},
          {"member_id": "CM-90321", "diagnosis": "M54.16", "cpt": "72148", "weeks": "6",
           "note_date": "2026-11-20", "neuro": ""}, "portal"),
    _case("C", "Patient C", "north",
          ["Northfield member NF-220954.",
           "Visit 2026-12-09. Low back pain, M54.50.",
           "Physical therapy attended twice a week for 7 weeks.",
           "Exam: strength and reflexes not recorded today.",
           "MRI lumbar spine without contrast requested (CPT 72148)."],
          {"member_id": ("NF-220954", 0), "diagnosis": ("M54.50", 1), "cpt": ("72148", 4),
           "weeks": ("7", 2), "note_date": ("2026-12-09", 1), "neuro": ("", None)},
          {"member_id": "NF-220954", "diagnosis": "M54.50", "cpt": "72148", "weeks": "7",
           "note_date": "2026-12-09", "neuro": "Weakness in right leg"}, "portal"),
    _case("D", "Patient D", "cedar",
          ["Cedar Mutual member CM-55180.",
           "Visit 2026-09-28. Low back pain, M54.50.",
           "Telephone note 2026-12-08: asks about imaging. No new visit.",
           "Physical therapy: 5 weeks attended.",
           "MRI lumbar spine without contrast, CPT 72148."],
          {"member_id": ("CM-55180", 0), "diagnosis": ("M54.50", 1), "cpt": ("72148", 4),
           "weeks": ("5", 3), "note_date": ("2026-09-28", 1), "neuro": ("", None)},
          {"member_id": "CM-55180", "diagnosis": "M54.50", "cpt": "72148", "weeks": "5",
           "note_date": "2026-12-08", "neuro": ""}, "fax"),
    _case("E", "Patient E", "harbor",
          ["Harbor Care member HC-7741.",
           "Visit 2026-12-01. Sciatica, right side, M54.31.",
           "Physical therapy: 5 weeks attended.",
           "Order: lumbar MRI without contrast, 72148."],
          {"member_id": ("HC-7741", 0), "diagnosis": ("M54.31", 1), "cpt": ("72148", 3),
           "weeks": ("5", 2), "note_date": ("2026-12-01", 1), "neuro": ("", None)},
          {"member_id": "HC-7741", "diagnosis": "M54.31", "cpt": "72148", "weeks": "5",
           "note_date": "2026-12-01", "neuro": ""}, "phone"),
    _case("F", "Patient F", "north",
          ["Northfield member NF-663018.",
           "Visit 2026-12-11. Radiculopathy, lumbar region, M54.16.",
           "Physical therapy attended for 9 weeks.",
           "Exam: numbness along the outer right foot.",
           "Order: MRI lumbar spine without contrast, CPT 72148."],
          {"member_id": ("NF-663018", 0), "diagnosis": ("M54.16", 1), "cpt": ("72148", 4),
           "weeks": ("9", 2), "note_date": ("2026-12-11", 1), "neuro": ("Numbness along the outer right foot", 3)},
          {"member_id": "NF-663018", "diagnosis": "M54.16", "cpt": "72148", "weeks": "9",
           "note_date": "2026-12-11", "neuro": "Numbness along the outer right foot"}, "portal"),
])
