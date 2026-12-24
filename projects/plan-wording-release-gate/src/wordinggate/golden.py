"""Thirty questions with answers read by hand from the sample plan documents.

`basis` is the wording the expert read when approving the answer. When an amendment moves the
governing wording away from it, the test is stale and may no longer pass or fail a release.
"""

LF, QL = "Larkspur Foods", "Quarry Lane Schools"
LF25, LF26 = f"{LF} plan document 2025", f"{LF} plan document 2026"
QL25, QL26 = f"{QL} plan document 2025", f"{QL} plan document 2026"
A1, A2, A3, QA1 = f"{LF} Amendment 1", f"{LF} Amendment 2", f"{LF} Amendment 3", f"{QL} Amendment 1"


def _t(id, group, option, date, question, value=None, condition="", doc="", key=""):
    return {"id": id, "group": group, "option": option, "date": date, "question": question,
            "value": value, "condition": condition, "basis": f"{doc} | {key}" if value else "", "silent": value is None}


GOLDEN = [
    _t("P1", LF, "PPO", "2026-05-12", "How many physical therapy visits does the member get?",
       "20 visits", "prior authorization is required after visit 8", A1, "3.1"),
    _t("P2", LF, "PPO", "2026-02-10", "How many PT visits are covered this year?",
       "40 visits", "prior authorization is required after visit 12", LF26, "3.1"),
    _t("P3", LF, "PPO", "2026-08-03", "What does a telehealth visit cost?", "$20 copay", "", A2, "2.1/telehealth visit"),
    _t("P4", LF, "PPO", "2026-09-15", "What is the copay for insulin?",
       "$35 copay", "", LF26, "2.1/insulin, 30-day supply"),
    _t("P5", LF, "PPO", "2026-10-06", "What does a specialist visit cost?", "$45 copay", "", LF26, "2.1/specialist visit"),
    _t("P6", QL, "PPO", "2026-09-10", "What is the copay for an emergency room visit?",
       "$250 copay", "waived if admitted", QL26, "2.1/emergency room visit"),
    _t("P7", QL, "PPO", "2026-04-14", "What does an MRI of the knee cost?", "$100 copay", "", QL25, "2.1/mri or ct scan"),
    _t("P8", QL, "PPO", "2026-08-20", "How long does a provider have to file a claim?", "270 days", "", QL26, "5.1"),
    _t("P9", QL, "PPO", "2026-09-22", "What does the plan pay outside the network?", "60%", "", QL26, "3.4"),
    _t("P10", QL, "PPO", "2026-09-02", "Is LASIK eye surgery covered?"),
    _t("H1", LF, "HDHP", "2026-03-20", "What is the deductible for one person?",
       "$2,000", "", LF26, "1.1/deductible, one person"),
    _t("H2", LF, "HDHP", "2025-11-05", "What is the individual deductible?",
       "$1,800", "", LF25, "1.1/deductible, one person"),
    _t("H3", LF, "HDHP", "2026-08-03", "What does a telehealth visit cost?",
       "$0", "after deductible", A2, "2.1/telehealth visit"),
    _t("H4", LF, "HDHP", "2026-09-15", "What is the copay for insulin?",
       "$35 copay", "deductible does not apply", A3, "2.1/insulin, 30-day supply"),
    _t("H5", LF, "HDHP", "2026-08-10", "What is the copay for insulin?",
       "$35 copay", "after deductible", LF26, "2.1/insulin, 30-day supply"),
    _t("H6", LF, "HDHP", "2026-10-06", "What does a specialist visit cost?",
       "20%", "after deductible", LF26, "2.1/specialist visit"),
    _t("H7", LF, "HDHP", "2026-06-18", "How many physical therapy visits does the member get?",
       "20 visits", "prior authorization is required after visit 8", A1, "3.1"),
    _t("H8", LF, "HDHP", "2026-05-30", "How long does the member have to file a claim?", "365 days", "", LF26, "5.1"),
    _t("H9", LF, "HDHP", "2026-09-08", "What does an ER visit cost?",
       "20%", "after deductible", LF26, "2.1/emergency room visit"),
    _t("H10", LF, "HDHP", "2026-07-21", "Does the plan cover acupuncture?"),
    _t("E1", QL, "EPO", "2026-07-15", "What is the copay for urgent care?", "$35 copay", "", QA1, "2.1/urgent care visit"),
    _t("E2", QL, "EPO", "2026-05-19", "What is the copay for urgent care?", "$40 copay", "", QL25, "2.1/urgent care visit"),
    _t("E3", QL, "EPO", "2026-09-03", "How many chiropractic visits are covered?",
       "20 chiropractic visits", "X-rays taken by a chiropractor are not covered", QL26, "3.2"),
    _t("E4", QL, "EPO", "2026-10-06", "How many chiropractor visits does the member get?",
       "20 chiropractic visits", "X-rays taken by a chiropractor are not covered", QL26, "3.2"),
    _t("E5", QL, "EPO", "2026-10-06", "What does an MRI cost?", "$90 copay", "", QL26, "2.1/mri or ct scan"),
    _t("E6", QL, "EPO", "2026-08-12", "Does the plan pay for a doctor outside the network?",
       "pays nothing", "except for emergency care", QL26, "3.4"),
    _t("E7", QL, "EPO", "2026-03-11", "How many PT visits are covered?",
       "60 visits", "prior authorization is required after visit 20", QL25, "3.1"),
    _t("E8", QL, "EPO", "2026-09-18", "What does a generic drug cost?",
       "$5 copay", "", QL26, "2.1/generic drug, 30-day supply"),
    _t("E9", QL, "EPO", "2026-08-26", "What happens if a hospital stay had no prior authorization?",
       "$400", "", QL26, "4.1"),
    _t("E10", QL, "EPO", "2026-08-05", "Are fertility treatments covered?"),
]
