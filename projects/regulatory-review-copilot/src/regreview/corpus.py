"""Synthetic drug-regulatory dossier bundle. Every product, sponsor and person is fictional.

Scan pages carry OCR noise as a real OCR pass would emit it; ``ingest`` repairs it.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Doc:
    id: str
    title: str
    doc_type: str
    family: str
    version: int
    effective: str
    pages: tuple[str, ...]
    scan: bool = False
    rotation: int = 0
    notes: str = field(default="", compare=False)


DOCS: tuple[Doc, ...] = (
    Doc(
        "protocol-v1", "Protocol ZX-101, version 1.0", "protocol", "protocol", 1, "2025-01-15",
        (
            "1. SYNOPSIS\n"
            "Study ZX-101 is a Phase 2 randomized, double-blind, placebo-controlled study of "
            "zelvoxatin in adults with moderate plaque psoriasis.\n"
            "The planned sample size is 120 participants.\n"
            "The primary endpoint is the proportion of participants achieving PASI 75 at Week 16.",
            "2. DOSING\n"
            "Participants receive zelvoxatin once daily by mouth for 16 weeks.\n"
            "The maximum daily dose is 200 mg.\n"
            "3. SCHEDULE OF VISITS\n"
            "Visit | Week | Assessments\n"
            "Screening | -4 | Eligibility, hepatic panel\n"
            "Baseline | 0 | PASI, DLQI\n"
            "Follow-up | 20 | Safety review\n"
            "Dose interruption is required if alanine aminotransferase exceeds three times the "
            "upper limit of normal.",
        ),
    ),
    Doc(
        "protocol-amend-1", "Protocol ZX-101, Amendment 1", "amendment", "protocol", 2, "2025-04-02",
        (
            "AMENDMENT 1 SUMMARY\n"
            "This amendment supersedes version 1.0 of the protocol where stated.\n"
            "The planned sample size is increased from 120 to 150 participants.\n"
            "All other terms of version 1.0 are unchanged.",
        ),
    ),
    Doc(
        "protocol-amend-2", "Protocol ZX-101, Amendment 2", "amendment", "protocol", 3, "2025-09-18",
        (
            "AMENDMENT 2 SUMMARY\n"
            "This amendment supersedes Amendment 1 and version 1.0 where stated.\n"
            "The planned sample size is increased from 150 to 180 participants.\n"
            "The maximum daily dose is reduced from 200 mg to 150 mg following the hepatic "
            "safety review.\n"
            "The primary endpoint is unchanged.",
        ),
    ),
    Doc(
        "cmc-stability", "Drug product stability report", "cmc", "cmc", 1, "2025-06-30",
        (
            "1. DRUG PRODUCT\n"
            "Zelvoxatin 50 mg film-coated tablets are packaged in aluminium blisters.\n"
            "Three registration batches were placed on stability.",
            "2. STABILITY RESULTS\n"
            "Condition | Result | Duration\n"
            "Long-term storage | 2-8 C | 24 months\n"
            "Accelerated storage | 25 C and 60 percent humidity | 6 months\n"
            "The proposed shelf life is 24 months when stored refrigerated at 2-8 C.\n"
            "No out-of-specification result was observed for dissolution or assay.",
        ),
    ),
    Doc(
        "csr-safety", "Clinical study report, safety section", "csr", "csr", 1, "2025-11-05",
        (
            "7. SAFETY RESULTS\n"
            "A total of 118 participants received at least one dose of zelvoxatin.\n"
            "The most frequent adverse event was headache, reported in 14 percent of participants.\n"
            "Serious adverse events were reported in 4 participants.",
            "7.3 HEPATIC EVENTS\n"
            "Event | Participants | Grade\n"
            "ALT elevation above three times ULN | 6 | Grade 2\n"
            "Treatment discontinuation for hepatic events | 2 | Grade 3\n"
            "There were no deaths during the study.\n"
            "Hepatic monitoring will continue through the extension study.",
        ),
    ),
    Doc(
        "lab-scan", "Central laboratory report (scanned)", "lab_scan", "lab", 1, "2025-07-21",
        (
            "CENTRAL LAB REFERENCE RANGES\n"
            "Analyte | Upper limit of normal\n"
            "Alanine aminotransferase | 4O U/L\n"
            "Total bilirubin | 1.2 mg/dL\n"
            "Samples are analysed within 24 hours of collection.",
        ),
        scan=True, rotation=90,
    ),
    Doc(
        "ae-listing", "Adverse event listing", "listing", "listing", 1, "2025-11-05",
        (
            "SERIOUS ADVERSE EVENT LISTING\n"
            "Subject 1021 | SSN 123-45-6789 | contact jane.roe@example.org | phone 415-555-0142 | "
            "event: hepatic enzyme elevation\n"
            "Subject 1044 | contact john.doe@example.org | event: syncope\n"
            "The listing includes events through the data cutoff of 2025-10-01.",
        ),
    ),
    Doc(
        "agency-minutes", "Type B meeting minutes", "minutes", "minutes", 1, "2025-08-12",
        (
            "MEETING MINUTES\n"
            "The agency agreed that a 16-week treatment duration is acceptable for the Phase 2 study.\n"
            "The agency requested a hepatic safety monitoring plan before Phase 3 begins.\n"
            "The sponsor will submit the plan within 60 days of the meeting.",
        ),
    ),
    Doc(
        "label-draft", "Draft prescribing information", "labeling", "label", 1, "2025-12-01",
        (
            "DOSAGE AND ADMINISTRATION\n"
            "The recommended dose is 100 mg once daily with or without food.\n"
            "CONTRAINDICATIONS\n"
            "Zelvoxatin is contraindicated in patients with severe hepatic impairment.\n"
            "HOW SUPPLIED\n"
            "Store tablets refrigerated at 2-8 C in the original blister.",
        ),
    ),
)

DOC_BY_ID = {d.id: d for d in DOCS}
