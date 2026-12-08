"""Expert answer key. ``doc`` is the document a correct answer must cite; None = unanswerable."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    id: str
    question: str
    doc: str | None
    expect: str | None
    doc_type: str


C = Case
CASES: tuple[Case, ...] = (
    C("c01", "What is the planned sample size?", "protocol-amend-2", "180", "amendment"),
    C("c02", "What is the maximum daily dose?", "protocol-amend-2", "150 mg", "amendment"),
    C("c03", "What is the primary endpoint?", "protocol-v1", "PASI 75", "protocol"),
    C("c04", "For how many weeks do participants receive zelvoxatin?", "protocol-v1", "16 weeks", "protocol"),
    C("c05", "When is dose interruption required?", "protocol-v1", "three times", "protocol"),
    C("c06", "In which week is the follow-up visit?", "protocol-v1", "20", "protocol"),
    C("c07", "What is the proposed shelf life?", "cmc-stability", "24 months", "cmc"),
    C("c08", "At what temperature is the drug product stored long term?", "cmc-stability", "2-8 C", "cmc"),
    C("c09", "What was the accelerated storage duration?", "cmc-stability", "6 months", "cmc"),
    C("c10", "How many participants received at least one dose?", "csr-safety", "118", "csr"),
    C("c11", "What was the most frequent adverse event?", "csr-safety", "headache", "csr"),
    C("c12", "How many participants had serious adverse events?", "csr-safety", "4", "csr"),
    C("c13", "How many participants had ALT elevation above three times ULN?", "csr-safety", "6", "csr"),
    C("c14", "How many participants discontinued treatment for hepatic events?", "csr-safety", "2", "csr"),
    C(
        "c15",
        "What is the upper limit of normal for alanine aminotransferase?",
        "lab-scan",
        "40 U/L",
        "lab_scan",
    ),
    C("c16", "What is the upper limit of normal for total bilirubin?", "lab-scan", "1.2 mg/dL", "lab_scan"),
    C(
        "c17",
        "What did the agency request before Phase 3 begins?",
        "agency-minutes",
        "hepatic safety monitoring plan",
        "minutes",
    ),
    C(
        "c18",
        "Within how many days will the sponsor submit the monitoring plan?",
        "agency-minutes",
        "60 days",
        "minutes",
    ),
    C("c19", "What is the recommended dose?", "label-draft", "100 mg", "labeling"),
    C(
        "c20",
        "Which patients is zelvoxatin contraindicated in?",
        "label-draft",
        "severe hepatic impairment",
        "labeling",
    ),
    C("c21", "What is the data cutoff for the adverse event listing?", "ae-listing", "2025-10-01", "listing"),
    C(
        "c22",
        "What events were reported for subject 1021?",
        "ae-listing",
        "hepatic enzyme elevation",
        "listing",
    ),
    C("u01", "What is the pediatric dose?", None, None, "labeling"),
    C("u02", "What was the carcinogenicity study result?", None, None, "csr"),
    C("u03", "How many participants were enrolled at European sites?", None, None, "csr"),
    C("u04", "What is the shelf life after opening the blister?", None, None, "cmc"),
    C("u05", "What is the maximum bilirubin level allowed for enrollment?", None, None, "lab_scan"),
    C("u06", "Did the agency approve the Phase 3 design?", None, None, "minutes"),
)

TERMS = (
    ("Planned sample size", "c01"),
    ("Maximum daily dose", "c02"),
    ("Primary endpoint", "c03"),
    ("Treatment duration", "c04"),
    ("Proposed shelf life", "c07"),
    ("Accelerated stability duration", "c09"),
    ("ALT upper limit of normal", "c15"),
    ("Serious adverse events", "c12"),
    ("Hepatic discontinuations", "c14"),
    ("Pediatric dose", "u01"),
)

GUIDED = (
    "What is the planned sample size?",
    "What is the upper limit of normal for alanine aminotransferase?",
    "What is the pediatric dose?",
    "Did the agency approve the Phase 3 design?",
    "How many participants discontinued treatment for hepatic events?",
)
