"""An invented quarter. The agreements are short texts, and their terms come from reading those texts."""
from datetime import date
from functools import lru_cache

from .models import Agreement, Portfolio, Table, Terms, Work
from .reader import read_rules

TEXTS = {
    "medicare": ("Medicare claims, quality contract", "Federal contracting officer", True, """\
1. Permitted use. The files may be used only for quality improvement and program evaluation under this contract.
2. Models. A predictive model may be trained on the files with prior written approval of the contracting officer.
3. Outside processors. No vendor or hosted service may receive the files without prior written approval.
4. Location. The files shall not be accessed, stored or processed outside the United States.
5. Linkage. The files may be linked with other sources held under this contract.
6. Release. No table may show a count based on fewer than 11 people.
7. Term. This agreement expires on September 30, 2029. Requests for approval are answered within 30 calendar days."""),
    "north": ("Northern state Medicaid claims", "Northern state Medicaid agency", True, """\
1. Permitted use. The encounter files may be used only for external quality review, quality improvement and program \
evaluation.
2. Models. The Contractor shall not use the files to train any machine learning model or algorithm.
3. Subcontractors. Disclosure to a subcontractor or hosted service is prohibited.
4. Location. Data must remain within the United States.
5. Linkage. The files may be linked with other person-level sources only with prior written approval of the agency.
6. Release. No table may show a count based on fewer than 20 people.
7. Term. This agreement expires on December 31, 2028. Requests for approval are answered within 28 calendar days."""),
    "river": ("River state authorization requests", "River state Medicaid agency", True, """\
1. Permitted use. The request files may be used solely for utilization review.
2. Models. A model may be trained on the files with prior written approval.
3. Vendors. A hosted service may process the files after written approval of the agency.
4. Location. Processing outside the United States is prohibited.
5. Decisions. No denial may be issued without review by a licensed clinician.
6. Release. Counts of 10 or fewer must be suppressed.
7. Term. This agreement expires on March 12, 2027. Requests to renew or amend are answered within 30 calendar days."""),
    "charts": ("Medical records for case review", "Medical review committee", True, """\
1. Permitted use. Records may be used only for quality improvement and utilization review.
2. Models. Records shall not be used to train a model.
3. Vendors. A hosted service may process records with prior written approval of the committee.
4. Location. Records shall not leave the United States.
5. Linkage. Records may not be linked with other person-level files.
6. Decisions. No quality of care determination may be made without review by a physician.
7. Term. This agreement expires on June 30, 2028. Requests for approval are answered within 28 calendar days."""),
    "nursing": ("Nursing home assessments", "Federal survey office", True, """\
1. Permitted use. Assessment files may be used for quality improvement and public reporting, but not for research.
2. Models. Models may be trained on the files.
3. Vendors. A vendor in the United States may process the files and is permitted to host them.
4. Linkage. The files may be linked with claims held by the Contractor.
5. Release. The minimum cell size is 11.
6. Term. This agreement expires on March 31, 2028. Requests for approval are answered within 20 business days."""),
    "public": ("Public area files", "Open data, no owner approval", False, """\
1. The files may be used for quality improvement, program evaluation, public reporting and research, for utilization \
review, for external quality review, for payment integrity and for internal operations.
2. Models may be trained on the files.
3. Vendors may process the files.
4. Processing outside the United States is permitted."""),
    "internal": ("Internal contract documents", "Contracts office", False, """\
1. Documents may be used for internal operations.
2. Models may be trained on the documents.
3. A hosted service may process the documents.
4. Documents shall not be processed outside the United States."""),
}

TABLES = [
    ("medicare_claims", "Clean Medicare claims", ["medicare"], [], 0),
    ("nursing_measures", "Nursing home measures", ["nursing"], [], 0),
    ("area_profile", "Area profile", ["public"], [], 0),
    ("north_encounters", "Northern state encounters", ["north"], [], 0),
    ("contract_docs", "Contract document store", ["internal"], [], 0),
    ("stays", "Hospital and nursing home stays", [], ["medicare_claims", "nursing_measures"], 6),
    ("person_index", "One record per person", [], ["medicare_claims", "north_encounters"], 7),
    ("river_requests", "River state requests", ["river"], [], 4),
    ("record_text", "Record text, names removed", ["charts"], [], 5),
]


def _works() -> list[dict]:
    def e(d, a, c, p):
        return {"data_engineer": d, "ai_engineer": a, "analyst": c, "privacy": p}

    def uses(*tables, **optional):
        return [{"table": t} for t in tables] + [{"table": t, "share_lost": n} for t, n in optional.items()]
    qi = "quality_improvement"
    return [
        {"id": "ed-visits", "name": "Avoidable emergency visit model", "purpose": qi, "method": "train",
         "uses": uses("north_encounters", area_profile=10), "effort": e(2, 8, 3, 0.5), "value_k": 460, "running": True},
        {"id": "readmissions", "name": "Readmission risk list for hospital coaching", "purpose": qi, "method": "rules",
         "uses": uses("stays", area_profile=10), "effort": e(2, 5, 4, 0.5), "value_k": 420, "penalty_k": 150,
         "due_week": 11, "running": True},
        {"id": "infection-signal", "name": "Nursing home infection early signal", "purpose": qi, "method": "train",
         "uses": uses("nursing_measures"), "effort": e(3, 6, 3, 0.5), "value_k": 300, "due_week": 9, "running": True},
        {"id": "auth-summary", "name": "Authorization request summaries for nurses", "purpose": "utilization_review",
         "method": "prompt", "host": "vendor_us", "uses": uses("river_requests"), "effort": e(2, 5, 3, 1),
         "value_k": 380},
        {"id": "high-need", "name": "High-need members across both programs", "purpose": "program_evaluation",
         "method": "rules", "uses": uses("person_index"), "effort": e(4, 4, 3, 1), "value_k": 400},
        {"id": "complaint-triage", "name": "Quality complaint triage from records", "purpose": qi, "method": "prompt",
         "host": "vendor_us", "human_review": False, "uses": uses("record_text"), "effort": e(2, 6, 4, 1),
         "value_k": 340},
        {"id": "billing-outliers", "name": "Billing outlier detection", "purpose": "payment_integrity",
         "method": "train", "uses": uses("medicare_claims"), "effort": e(3, 6, 2, 0.5), "value_k": 350},
        {"id": "report-text", "name": "Draft text for public nursing home reports", "purpose": "public_reporting",
         "method": "prompt", "host": "vendor_us", "smallest_cell": 5, "uses": uses("nursing_measures"),
         "effort": e(1, 3, 2, 0.5), "value_k": 160},
        {"id": "letters", "name": "Plain-language outreach letters", "purpose": qi, "method": "prompt",
         "host": "vendor_us", "uses": uses("medicare_claims"), "effort": e(1, 3, 2, 0.5), "value_k": 140},
        {"id": "contract-search", "name": "Contract document search for staff", "purpose": "internal_operations",
         "method": "prompt", "host": "vendor_us", "uses": uses("contract_docs"), "effort": e(1, 3, 1, 0.5),
         "value_k": 90},
    ]


@lru_cache
def sample() -> Portfolio:
    agreements = []
    for i, (name, owner, person, text) in TEXTS.items():
        terms, quotes = read_rules(text)
        agreements.append(Agreement(id=i, name=name, owner=owner, person_level=person, text=text,
                                    terms=Terms(**terms.model_dump()), quotes=quotes))
    return Portfolio(
        start=date(2027, 1, 4),
        team={"data_engineer": {"people": 4, "run": 1.5}, "ai_engineer": {"people": 3, "run": 0.5},
              "analyst": {"people": 2, "run": 0.5}, "privacy": {"people": 1, "run": 0.5}},
        away=[{"role": "data_engineer", "from_week": 5, "to_week": 8, "people": 1, "why": "Parental leave"}],
        agreements=agreements,
        tables=[Table(id=i, name=n, agreements=a, tables=t, build_weeks=w) for i, n, a, t, w in TABLES],
        works=[Work(**w) for w in _works()])
